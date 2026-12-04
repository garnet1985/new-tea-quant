"""升级 handoff：续跑 marker、updater 备份/覆盖/回滚、re-exec。"""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import helper
from core.infra.updater.constants import UPGRADE_MARKER_FILE as MARKER_FILE
from runtime_manifest import ORCHESTRATOR_RUNTIME_FILES

# 阶段顺序（后者包含前者已完成）
STAGE_ORDER = (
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
    "progress_ui",  # 新 core ready；可选拉起进度 BFF（长步骤可见）
    "deps",
    "migrated",
    "semantic_plans",
    "post_upgrade",
    "cleaned",
    "done",
)


class HandoffError(RuntimeError):
    """handoff / marker 相关失败。"""


@dataclass
class UpgradeMarker:
    target_version: str = ""
    from_version: str = ""
    stage: str = "probed"
    zip_path: Optional[str] = None
    staging_dir: Optional[str] = None
    updater_backup_dir: Optional[str] = None
    zip_url: Optional[str] = None
    min_upgrade_from: Optional[str] = None
    sha256: Optional[str] = None
    updated_at: str = field(default_factory=lambda: _utc_now())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UpgradeMarker":
        def _opt_str(key: str) -> Optional[str]:
            v = data.get(key)
            if v is None:
                return None
            s = str(v).strip()
            return s or None

        return cls(
            target_version=str(data.get("target_version") or "").strip(),
            from_version=str(data.get("from_version") or "").strip(),
            stage=str(data.get("stage") or "probed").strip() or "probed",
            zip_path=_opt_str("zip_path"),
            staging_dir=_opt_str("staging_dir"),
            updater_backup_dir=_opt_str("updater_backup_dir"),
            zip_url=_opt_str("zip_url"),
            min_upgrade_from=_opt_str("min_upgrade_from"),
            sha256=_opt_str("sha256"),
            updated_at=str(data.get("updated_at") or _utc_now()),
        )


def marker_path(repo_root: Path) -> Path:
    return helper.update_bundle_dir(repo_root) / "cache" / MARKER_FILE


def load_marker(repo_root: Path) -> Optional[UpgradeMarker]:
    path = marker_path(repo_root)
    raw = helper.read_json_dict(path)
    if raw is None:
        return None
    try:
        return UpgradeMarker.from_dict(raw)
    except (TypeError, ValueError, KeyError):
        return None


def save_marker(repo_root: Path, marker: UpgradeMarker) -> Path:
    path = marker_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    marker.updated_at = _utc_now()
    path.write_text(
        json.dumps(marker.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def clear_marker(repo_root: Path) -> None:
    path = marker_path(repo_root)
    if path.is_file():
        path.unlink()


def stage_index(stage: str) -> int:
    try:
        return STAGE_ORDER.index(stage)
    except ValueError:
        return -1


def stage_reached(marker: UpgradeMarker, stage: str) -> bool:
    """marker.stage 是否已达到或超过 ``stage``。"""
    return stage_index(marker.stage) >= stage_index(stage)


def advance_stage(repo_root: Path, marker: UpgradeMarker, stage: str) -> UpgradeMarker:
    if stage_index(stage) < 0:
        raise HandoffError(f"未知升级阶段: {stage}")
    if stage_index(stage) > stage_index(marker.stage):
        marker.stage = stage
    save_marker(repo_root, marker)
    return marker


def is_continue_run(repo_root: Path) -> bool:
    """环境变量或 marker 表明本进程应从 handoff 后续跑。"""
    if helper._env_truthy("NTQ_UPDATE_CONTINUE"):
        return True
    m = load_marker(repo_root)
    return m is not None and stage_reached(m, "updater_replaced") and not stage_reached(m, "done")


def userspace_updater_dir(repo_root: Path) -> Path:
    try:
        from core.infra.project_context import ProjectContext

        if ProjectContext.path.get_project_root().resolve() == repo_root.resolve():
            return ProjectContext.path.get_updater_directory().resolve()
    except Exception:
        pass
    return (repo_root / "userspace" / "system" / "updater").resolve()


def backup_userspace_updater(repo_root: Path) -> Path:
    """覆盖前备份 ``userspace/system/updater``。"""
    src = userspace_updater_dir(repo_root)
    bundle = helper.update_bundle_dir(repo_root)
    dest = bundle / "updater-backup" / _utc_stamp()
    if src.is_dir():
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
    else:
        dest.mkdir(parents=True, exist_ok=True)
    return dest


def restore_userspace_updater(repo_root: Path, backup_dir: Path) -> None:
    """re-exec 失败时用备份恢复 updater。"""
    if not backup_dir.is_dir():
        raise HandoffError(f"updater 备份不存在: {backup_dir}")
    dest = userspace_updater_dir(repo_root)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(backup_dir, dest)


def replace_userspace_updater_from_staging(repo_root: Path, staging_dir: Path) -> List[str]:
    """
    从解压后的新包 staging 拷贝 orchestrator 运行时文件到 userspace updater。
    源：``staging/core/infra/updater/core/orchestrator/``。
    """
    src_dir = (
        staging_dir / "core" / "infra" / "updater" / "core" / "orchestrator"
    ).resolve()
    if not src_dir.is_dir():
        raise HandoffError(f"staging 中缺少新版 updater: {src_dir}")
    dest = userspace_updater_dir(repo_root)
    dest.mkdir(parents=True, exist_ok=True)
    written: List[str] = []
    for name in ORCHESTRATOR_RUNTIME_FILES:
        src = src_dir / name
        if not src.is_file():
            continue
        out = dest / name
        shutil.copy2(src, out)
        written.append(str(out))
    if "pipeline.py" not in {Path(p).name for p in written}:
        raise HandoffError("staging updater 未包含 pipeline.py，拒绝覆盖")
    return written


def reexec_userspace_updater(repo_root: Path) -> None:
    """
    用新 updater 的 ``run_apply.py`` 替换当前进程（``NTQ_UPDATE_CONTINUE=1``）。
    成功则不返回；失败抛错供调用方回滚。
    """
    import subprocess

    run_apply = userspace_updater_dir(repo_root) / "run_apply.py"
    if not run_apply.is_file():
        raise HandoffError(f"缺少 run_apply.py: {run_apply}")
    py = helper.python_for_repo_commands(repo_root)
    env = os.environ.copy()
    env["NTQ_UPDATE_CONTINUE"] = "1"
    env.setdefault("PYTHONPATH", str(repo_root.resolve()))
    argv = [str(py), str(run_apply), "--repo-root", str(repo_root), "-y"]
    if os.name == "nt":
        # 子进程会重新抢 lock；同步 wait 前必须先释放，否则互锁。
        # POSIX 走 execve，fd/锁随进程替换，不必提前释放（缩小无锁窗口）。
        helper.release_active_upgrade_lock()
        completed = subprocess.run(argv, env=env, check=False)
        raise SystemExit(int(completed.returncode))
    os.execve(str(py), argv, env)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
