"""升级产品 UX 支撑（探测 / 状态 / session / 触发）。

BFF 经 ``Updater.ux`` 调用。写盘编排仍由 userspace updater 子进程执行，
本模块不在 BFF 进程内跑 pipeline。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.infra.updater.constants import UPGRADE_MARKER_FILE as MARKER_FILE
from core.infra.updater.constants import UPGRADE_SESSION_FILE as SESSION_FILE

# marker.stage → 用户可见阶段（进度页用；切换期之前归 switching）
_UI_PHASES: List[Dict[str, Any]] = [
    {
        "id": "switching",
        "label": "切换到新版本",
        "stages": (
            "probed",
            "downloaded",
            "extracted",
            "plan_loaded",
            "stopped",
            "updater_backed_up",
            "updater_replaced",
            "lift_out",
            "schema_snapshot",
            "mirrored",
            "restored",
            "progress_ui",
        ),
    },
    {
        "id": "deps",
        "label": "安装依赖",
        "stages": ("deps",),
    },
    {
        "id": "migrated",
        "label": "数据库迁移",
        "stages": ("migrated",),
    },
    {
        "id": "semantic_plans",
        "label": "执行升级脚本",
        "stages": ("semantic_plans",),
    },
    {
        "id": "finishing",
        "label": "收尾",
        "stages": ("post_upgrade", "cleaned", "done"),
    },
]

# 进度 UI 挂载门槛：新 core ready + progress_ui 阶段（仍可能缺 BFF 进程）
_PROGRESS_UI_STAGE_FLOOR = "progress_ui"

_STAGE_ORDER: tuple[str, ...] = tuple(
    s for phase in _UI_PHASES for s in phase["stages"]
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _repo_root() -> Path:
    from core.infra.project_context import ProjectContext

    return ProjectContext.path.get_project_root().resolve()


def _update_cache_dir(repo_root: Optional[Path] = None) -> Path:
    root = (repo_root or _repo_root()).resolve()
    try:
        from core.infra.project_context import ProjectContext

        if ProjectContext.path.get_project_root().resolve() == root:
            return (ProjectContext.path.get_userspace_ntq_directory() / "update" / "cache").resolve()
    except Exception:
        pass
    return (root / "userspace" / "system" / ".ntq" / "update" / "cache").resolve()


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def session_path(repo_root: Optional[Path] = None) -> Path:
    return _update_cache_dir(repo_root) / SESSION_FILE


def marker_path(repo_root: Optional[Path] = None) -> Path:
    return _update_cache_dir(repo_root) / MARKER_FILE


def save_session(
    *,
    route: str = "",
    strategy_key: str = "",
    target_version: str = "",
    extra: Optional[Dict[str, Any]] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """记下升级前工作位置（userspace，勿只靠 localStorage）。"""
    payload: Dict[str, Any] = {
        "route": str(route or "").strip() or "/",
        "strategy_key": str(strategy_key or "").strip(),
        "target_version": str(target_version or "").strip(),
        "saved_at": _utc_now(),
        "pending_completion_message": True,
    }
    if isinstance(extra, dict):
        for k, v in extra.items():
            if k not in payload:
                payload[k] = v
    _write_json(session_path(repo_root), payload)
    return payload


def load_session(repo_root: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    return _read_json(session_path(repo_root))


def clear_session(repo_root: Optional[Path] = None) -> None:
    path = session_path(repo_root)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def consume_completion(repo_root: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """
    升级成功后取回 session 并清除「待提示」标记。

    若仍有未完成 marker，返回 None（勿假装完成）。
    """
    marker = _read_json(marker_path(repo_root))
    if marker is not None:
        stage = str(marker.get("stage") or "").strip()
        if stage and stage != "done":
            return None
    session = load_session(repo_root)
    if not session or not session.get("pending_completion_message"):
        return None
    session = dict(session)
    session["pending_completion_message"] = False
    clear_session(repo_root)
    return session


def _stage_index(stage: str) -> int:
    try:
        return _STAGE_ORDER.index(stage)
    except ValueError:
        return -1


def _phase_for_stage(stage: str) -> Dict[str, Any]:
    for phase in _UI_PHASES:
        if stage in phase["stages"]:
            return phase
    return _UI_PHASES[0]


def _progress_ui_ready(stage: str) -> bool:
    """镜像+还原完成后，长步骤才适合挂进度页（BFF 进程另论）。"""
    floor = _stage_index(_PROGRESS_UI_STAGE_FLOOR)
    cur = _stage_index(stage)
    if floor < 0 or cur < 0:
        return False
    return cur >= floor


def get_status(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """读 marker + session，供进度页轮询。"""
    root = repo_root or _repo_root()
    marker = _read_json(marker_path(root))
    session = load_session(root)
    local_version = _read_local_version(root)

    if marker is None:
        return {
            "in_progress": False,
            "local_version": local_version or "",
            "from_version": "",
            "target_version": (session or {}).get("target_version") or "",
            "stage": "",
            "stage_label": "",
            "phase_id": "",
            "progress_ui_ready": False,
            "phases": _phases_payload(""),
            "session": session,
        }

    stage = str(marker.get("stage") or "").strip()
    in_progress = bool(stage) and stage != "done"
    phase = _phase_for_stage(stage) if stage else _UI_PHASES[0]
    return {
        "in_progress": in_progress,
        "local_version": local_version or "",
        "from_version": str(marker.get("from_version") or ""),
        "target_version": str(marker.get("target_version") or ""),
        "stage": stage,
        "stage_label": str(phase.get("label") or stage),
        "phase_id": str(phase.get("id") or ""),
        "progress_ui_ready": _progress_ui_ready(stage) if in_progress else False,
        "phases": _phases_payload(stage),
        "session": session,
        "updated_at": marker.get("updated_at"),
    }


def _phases_payload(current_stage: str) -> List[Dict[str, Any]]:
    cur_idx = _stage_index(current_stage) if current_stage else -1
    out: List[Dict[str, Any]] = []
    for phase in _UI_PHASES:
        last = phase["stages"][-1]
        last_idx = _stage_index(last)
        if cur_idx < 0:
            state = "pending"
        elif cur_idx > last_idx:
            state = "done"
        elif current_stage in phase["stages"]:
            state = "active"
        else:
            # 同 phase 内已过部分 stage
            first_idx = _stage_index(phase["stages"][0])
            if cur_idx >= first_idx:
                state = "active"
            else:
                state = "pending"
        out.append(
            {
                "id": phase["id"],
                "label": phase["label"],
                "state": state,
            }
        )
    return out


def _read_local_version(repo_root: Path) -> Optional[str]:
    path = repo_root / "core" / "system.json"
    data = _read_json(path)
    if not data:
        return None
    ver = data.get("version")
    return str(ver).strip() if isinstance(ver, str) and ver.strip() else None


def resolve_updater_dir(repo_root: Optional[Path] = None) -> Path:
    root = (repo_root or _repo_root()).resolve()
    try:
        from core.infra.project_context import ProjectContext

        via = ProjectContext.path.get_updater_directory()
        if (via / "upgrade_entry.py").is_file():
            return via.resolve()
    except Exception:
        pass
    userspace = root / "userspace" / "system" / "updater"
    if (userspace / "upgrade_entry.py").is_file():
        return userspace.resolve()
    orchestrator = root / "core" / "infra" / "updater" / "core" / "orchestrator"
    if (orchestrator / "upgrade_entry.py").is_file():
        return orchestrator.resolve()
    raise FileNotFoundError("未找到 userspace/system/updater 或 core/.../orchestrator")


def probe_update(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    非阻塞探测：子进程跑 ``upgrade_entry.py --probe``（编排侧 SSOT）。

    探测失败时 ``ok=False``，不抛给日常 Header（调用方决定是否展示）。
    """
    root = (repo_root or _repo_root()).resolve()
    updater = resolve_updater_dir(root)
    env = os.environ.copy()
    env.setdefault("PYTHONPATH", str(root))
    try:
        proc = subprocess.run(
            [sys.executable, str(updater / "upgrade_entry.py"), "--probe", "--repo-root", str(root)],
            cwd=str(updater),
            capture_output=True,
            text=True,
            timeout=float(os.environ.get("NTQ_UPDATE_CHECK_TIMEOUT") or "20"),
            env=env,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "ok": False,
            "update_available": False,
            "local_version": _read_local_version(root) or "",
            "detail": str(exc),
        }

    stdout = (proc.stdout or "").strip()
    # 取最后一行 JSON（忽略 [dev] 警告）
    payload = None
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                payload = None
            break

    if not isinstance(payload, dict):
        detail = (proc.stderr or stdout or f"exit {proc.returncode}").strip()
        return {
            "ok": False,
            "update_available": False,
            "local_version": _read_local_version(root) or "",
            "detail": detail[:500] or "探测失败",
        }

    payload.setdefault("ok", True)
    return payload


def preferred_ui_entry_path(*, fallback: str = "/strategy-design") -> str:
    """Launcher 打开浏览器时：升级进行中则进 ``/update``。"""
    try:
        status = get_status()
    except Exception:
        return fallback
    if status.get("in_progress"):
        return "/update"
    return fallback


def _truthy_env(name: str, env: Optional[Dict[str, str]] = None) -> bool:
    raw = (env or os.environ).get(name, "")
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def prepare_upgrade_child_env(
    repo_root: Optional[Path] = None,
    *,
    base: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """
    为 upgrade_entry 子进程补默认钩子（已有环境变量不覆盖）：

    - ``NTQ_UPDATE_KILL_CMD``：释放 UI 端口（停旧 BFF/FED）
    - ``NTQ_UPDATE_START_PROGRESS_UI_CMD``：拉起 ``launcher.py``（进度页）
    - ``NTQ_LAUNCHER_SKIP_INSTALL=1``：进度 launcher 不与流水线抢装依赖
    """
    root = (repo_root or _repo_root()).resolve()
    env = dict(base if base is not None else os.environ)
    env.setdefault("PYTHONPATH", str(root))

    py = sys.executable
    kill_snippet = (
        "from core.infra.setup.core.orchestrator import release_ui_listen_ports; "
        "release_ui_listen_ports()"
    )
    env.setdefault("NTQ_UPDATE_KILL_CMD", f"{py} -c {json.dumps(kill_snippet)}")

    launcher = root / "launcher.py"
    start_parts = [py, str(launcher)]
    if _truthy_env("NTQ_UI_DEV", env):
        start_parts.append("-d")
    # shlex-friendly single string for helper.start_progress_ui_hooks
    import shlex

    env.setdefault("NTQ_UPDATE_START_PROGRESS_UI_CMD", " ".join(shlex.quote(p) for p in start_parts))
    env.setdefault("NTQ_LAUNCHER_SKIP_INSTALL", "1")
    return env


def start_upgrade(
    *,
    session: Optional[Dict[str, Any]] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    记下 session（若给）并后台启动 ``upgrade_entry.py -y``。

    编排在子进程；本进程（BFF）随后可能被停服钩子杀掉。
    """
    root = (repo_root or _repo_root()).resolve()
    if session:
        save_session(
            route=str(session.get("route") or ""),
            strategy_key=str(session.get("strategy_key") or ""),
            target_version=str(session.get("target_version") or ""),
            extra={k: v for k, v in session.items() if k not in ("route", "strategy_key", "target_version")},
            repo_root=root,
        )

    updater = resolve_updater_dir(root)
    env = prepare_upgrade_child_env(root)
    log_path = _update_cache_dir(root) / "upgrade_ui_spawn.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_f = open(log_path, "a", encoding="utf-8")
    try:
        try:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    str(updater / "upgrade_entry.py"),
                    "-y",
                    "--repo-root",
                    str(root),
                ],
                cwd=str(updater),
                stdout=log_f,
                stderr=subprocess.STDOUT,
                env=env,
                start_new_session=True,
            )
        except OSError as exc:
            return {"started": False, "detail": str(exc)}
    finally:
        # 父进程关闭自己的句柄；子进程仍持有 dup 的 fd
        try:
            log_f.close()
        except OSError:
            pass

    return {
        "started": True,
        "pid": proc.pid,
        "log_path": str(log_path),
        "session": load_session(root),
        "hooks": {
            "kill": bool(env.get("NTQ_UPDATE_KILL_CMD")),
            "start_progress_ui": bool(env.get("NTQ_UPDATE_START_PROGRESS_UI_CMD")),
            "skip_install": env.get("NTQ_LAUNCHER_SKIP_INSTALL") == "1",
        },
    }
