"""
交互式应用升级入口（供 ``run_apply.py``、``start-cli -u``、BFF UX 共用）。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import helper
import handoff
from pipeline import (
    UpgradeContext,
    check_remote_has_newer_version,
    probe_release_for_upgrade,
    run_upgrade_pipeline,
)
from site_release import MinUpgradeFromError, ReleaseProbeError


def resolve_updater_dir(start: Optional[Path] = None) -> Path:
    """定位 ``userspace/system/updater``；开发源树为 ``core/infra/updater/core/orchestrator``。"""
    if start is not None:
        candidates = [start.resolve()]
    else:
        here = Path(__file__).resolve().parent
        candidates = [here]
    if not candidates[0].joinpath("pipeline.py").is_file():
        try:
            from core.infra.project_context import ProjectContext

            via_pc = ProjectContext.path.get_updater_directory()
            if (via_pc / "pipeline.py").is_file():
                return via_pc.resolve()
        except Exception:
            pass
        repo = candidates[0]
        for _ in range(8):
            for sub in (
                repo / "userspace" / "system" / "updater",
                repo / "core" / "infra" / "updater" / "core" / "orchestrator",
            ):
                if (sub / "pipeline.py").is_file():
                    return sub.resolve()
            if repo.parent == repo:
                break
            repo = repo.parent
    if not candidates[0].joinpath("pipeline.py").is_file():
        raise FileNotFoundError(
            "未找到 updater（userspace/system/updater 或 core/infra/updater/core/orchestrator）"
        )
    return candidates[0]


def repo_root_from_updater(updater_dir: Path) -> Path:
    u = updater_dir.resolve()
    if u.name == "updater" and u.parent.name == "system":
        return u.parent.parent.parent.resolve()
    if u.name == "orchestrator":
        return u.parents[4].resolve()
    return u.parent.resolve()


def _warn_dev_overrides() -> None:
    forced = (os.environ.get("NTQ_UPDATE_FORCE_NEWER_VERSION") or "").strip()
    if forced or helper._env_truthy("NTQ_UPDATE_FORCE_RUN"):
        label = forced or "dev (NTQ_UPDATE_FORCE_RUN)"
        print(f"[dev] 版本探测已绕过，假定远端版本：{label}", file=sys.stderr)
    local_zip = (os.environ.get("NTQ_UPDATE_LOCAL_ZIP") or "").strip()
    if local_zip:
        print(f"[dev] 将使用本地 zip：{local_zip}", file=sys.stderr)
    if helper._env_truthy("NTQ_UPDATE_SKIP_REEXEC"):
        print("[dev] NTQ_UPDATE_SKIP_REEXEC=1：handoff 后同进程继续", file=sys.stderr)


def _user_confirms_upgrade(newer_version: str) -> bool:
    try:
        ans = input(
            f"发现更新版本：{newer_version}，是否自动升级？（输入 y 或 yes 进行升级）"
        ).strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("y", "yes", "是", "好", "ok")


def probe_update_payload(repo_root: Path) -> Dict[str, Any]:
    """供 ``--probe`` / BFF：一行 JSON（stdout）。"""
    repo_root = repo_root.resolve()
    local_ver = helper.read_local_version(repo_root) or ""
    base: Dict[str, Any] = {
        "ok": True,
        "local_version": local_ver,
        "update_available": False,
        "remote_version": "",
        "min_upgrade_from": "",
        "zip_url": "",
        "detail": "",
    }
    if not local_ver:
        base["ok"] = False
        base["detail"] = "无法读取本地版本"
        return base

    continuing = handoff.is_continue_run(repo_root)
    if continuing:
        marker = handoff.load_marker(repo_root)
        base["update_available"] = True
        base["remote_version"] = getattr(marker, "target_version", "") or ""
        base["detail"] = "存在未完成的升级，可继续"
        base["in_progress"] = True
        base["stage"] = getattr(marker, "stage", "") or ""
        return base

    try:
        probe = probe_release_for_upgrade(repo_root)
    except MinUpgradeFromError as exc:
        base["ok"] = False
        base["detail"] = str(exc)
        return base
    except ReleaseProbeError as exc:
        base["ok"] = False
        base["detail"] = str(exc)
        return base

    if probe is None:
        base["detail"] = "已是最新版本"
        return base

    base["update_available"] = True
    base["remote_version"] = probe.version
    base["min_upgrade_from"] = probe.min_upgrade_from
    base["zip_url"] = probe.zip_url
    return base


def run_interactive_upgrade(
    repo_root: Path,
    *,
    assume_yes: bool = False,
) -> int:
    """
    探测远端版本 → 已最新则提示并返回；有新版本则询问用户 → 确认后执行 ``run_upgrade_pipeline``。
    若存在未完成 marker（续跑 / ``NTQ_UPDATE_CONTINUE``），跳过探测直接续跑。

    Returns:
        进程退出码（0 成功 / 取消 / 已最新；非 0 失败）。
    """
    repo_root = repo_root.resolve()
    local_ver = helper.read_local_version(repo_root)
    if not local_ver:
        print("无法读取本地版本（缺少 core/system.json 或 version 字段）", file=sys.stderr)
        return 1

    _warn_dev_overrides()

    continuing = handoff.is_continue_run(repo_root)
    if continuing:
        marker = handoff.load_marker(repo_root)
        print(
            f"继续未完成的升级"
            f"（目标 {getattr(marker, 'target_version', '?')}，阶段 {getattr(marker, 'stage', '?')}）…"
        )
        ctx = UpgradeContext(repo_root=repo_root)
        if marker is not None:
            ctx.target_version = marker.target_version or None
            ctx.zip_url = marker.zip_url
            ctx.probe_min_upgrade_from = marker.min_upgrade_from
            ctx.probe_sha256 = marker.sha256
            if marker.zip_path:
                ctx.zip_path = Path(marker.zip_path)
            if marker.staging_dir:
                ctx.staging_dir = Path(marker.staging_dir)
        lock = None
        try:
            lock = helper.acquire_upgrade_lock(repo_root)
        except helper.UpgradeBusyError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        try:
            run_upgrade_pipeline(ctx)
        except Exception as exc:
            print(f"升级失败: {exc}", file=sys.stderr)
            return 1
        finally:
            if lock is not None:
                lock.release()
        print("升级完成。")
        return 0

    try:
        probe = probe_release_for_upgrade(repo_root)
    except MinUpgradeFromError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except ReleaseProbeError as exc:
        # 无 FORCE 时官网失败：仍尝试旧 check（含 git fallback 开关）
        if helper._env_truthy("NTQ_UPDATE_ALLOW_GIT_FALLBACK"):
            print(f"官网探测失败（{exc}），尝试回退…", file=sys.stderr)
            try:
                newer = check_remote_has_newer_version(repo_root)
            except MinUpgradeFromError as e2:
                print(str(e2), file=sys.stderr)
                return 1
            if newer is None:
                print(f"已经是最新版本了（{local_ver}）")
                return 0
            probe = None
            target = newer
        else:
            print(f"升级探测失败: {exc}", file=sys.stderr)
            return 1
    else:
        if probe is None:
            print(f"已经是最新版本了（{local_ver}）")
            return 0
        target = probe.version

    if not assume_yes and not _user_confirms_upgrade(target):
        print("已取消升级。")
        return 0

    print("开始升级，请勿关闭终端…")
    ctx = UpgradeContext(
        repo_root=repo_root,
        target_version=target,
        from_version=local_ver,
    )
    if probe is not None:
        ctx.zip_url = probe.zip_url or None
        ctx.probe_min_upgrade_from = probe.min_upgrade_from
        ctx.probe_sha256 = probe.sha256
    lock = None
    try:
        lock = helper.acquire_upgrade_lock(repo_root)
    except helper.UpgradeBusyError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    try:
        run_upgrade_pipeline(ctx)
    except Exception as exc:
        print(f"升级失败: {exc}", file=sys.stderr)
        return 1
    finally:
        if lock is not None:
            lock.release()

    print(f"升级完成。当前版本请查看 core/system.json（目标版本 {target}）。")
    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="NTQ 应用升级（交互式）")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="仓库根目录（默认由 updater 路径推断）",
    )
    parser.add_argument("-y", "--yes", action="store_true", help="发现新版本时不询问，直接升级")
    parser.add_argument(
        "--probe",
        action="store_true",
        help="仅探测是否有新版本，向 stdout 打印一行 JSON 后退出",
    )
    args = parser.parse_args(argv)

    updater_dir = resolve_updater_dir()
    repo = args.repo_root.resolve() if args.repo_root else repo_root_from_updater(updater_dir)
    if args.probe:
        print(json.dumps(probe_update_payload(repo), ensure_ascii=False), flush=True)
        return 0
    return run_interactive_upgrade(repo, assume_yes=args.yes)


if __name__ == "__main__":
    raise SystemExit(main())
