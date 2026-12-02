"""将编排源码同步到 ``userspace/system/updater``（升级后反向写盘）。"""
from __future__ import annotations

from pathlib import Path

from core.infra.updater.core.orchestrator_sync import sync_orchestrator
from core.infra.updater.core.post_upgrade.registry import PostUpgradeRegistry


@PostUpgradeRegistry.register(
    "sync_userspace_updater",
    description="将 core/infra/updater/core/orchestrator 同步到 userspace/system/updater",
)
def sync_userspace_updater(repo_root: Path, context: dict) -> None:
    """
    写入目标：``repo_root`` 优先。

    仅当 ``repo_root`` 就是当前 ProjectContext 项目根时，才用
    ``get_updater_directory()``（覆盖外置 userspace）；异根（单测 / 沙盒）
    一律写 ``<repo_root>/userspace/system/updater``，避免污染真实仓库。
    """
    root = repo_root.resolve()
    dest = root / "userspace" / "system" / "updater"
    try:
        from core.infra.project_context import ProjectContext

        if ProjectContext.path.get_project_root().resolve() == root:
            dest = ProjectContext.path.get_updater_directory().resolve()
    except Exception:
        pass
    sync_orchestrator(dest)
