"""Updater 门面 — data_scripts / post_upgrade / runtime / ux。"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional

from .contracts import (
    MigrationScriptFn,
    PostUpgradeFn,
    PostUpgradeRunResult,
    RegisteredMigrationScript,
    RegisteredPostUpgradeAction,
)

if TYPE_CHECKING:
    from core.infra.db.contracts import DatabaseManager


class TypesNamespace:
    """与 ``contracts`` 同源的类型挂载点。"""

    MigrationScriptFn = MigrationScriptFn
    PostUpgradeFn = PostUpgradeFn
    RegisteredMigrationScript = RegisteredMigrationScript
    RegisteredPostUpgradeAction = RegisteredPostUpgradeAction
    PostUpgradeRunResult = PostUpgradeRunResult


class DataScriptsNamespace:
    """DB 迁移用单步数据脚本注册表。"""

    @staticmethod
    def register(
        action_id: str, *, description: str = ""
    ) -> Callable[[MigrationScriptFn], MigrationScriptFn]:
        from core.infra.updater.core.db.registry import DataScriptRegistry

        return DataScriptRegistry.register(action_id, description=description)

    @staticmethod
    def get(action_id: str) -> Optional[RegisteredMigrationScript]:
        from core.infra.updater.core.db.registry import DataScriptRegistry

        return DataScriptRegistry.get(action_id)

    @staticmethod
    def list() -> Dict[str, RegisteredMigrationScript]:
        from core.infra.updater.core.db.registry import DataScriptRegistry

        return DataScriptRegistry.list()

    @staticmethod
    def run(
        db: "DatabaseManager",
        action_id: str,
        *,
        context: Optional[dict] = None,
    ) -> None:
        from core.infra.updater.core.db.registry import DataScriptRegistry

        DataScriptRegistry.run(db, action_id, context=context)


class PostUpgradeNamespace:
    """升级收尾动作注册表与执行器。"""

    @staticmethod
    def register(
        action_id: str, *, description: str = ""
    ) -> Callable[[PostUpgradeFn], PostUpgradeFn]:
        from core.infra.updater.core.post_upgrade.registry import PostUpgradeRegistry

        return PostUpgradeRegistry.register(action_id, description=description)

    @staticmethod
    def get(action_id: str) -> Optional[RegisteredPostUpgradeAction]:
        from core.infra.updater.core.post_upgrade.registry import PostUpgradeRegistry

        return PostUpgradeRegistry.get(action_id)

    @staticmethod
    def list() -> List[RegisteredPostUpgradeAction]:
        from core.infra.updater.core.post_upgrade.registry import PostUpgradeRegistry

        return PostUpgradeRegistry.list()

    @staticmethod
    def run(
        repo_root: Path,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> PostUpgradeRunResult:
        from core.infra.updater.core.post_upgrade.runner import PostUpgradeRunner

        return PostUpgradeRunner.run(repo_root, context=context)


class RuntimeNamespace:
    """运行时拷贝（userspace updater）；不在此启动升级流水线。"""

    @staticmethod
    def sync_orchestrator(dest: Path) -> List[str]:
        from core.infra.updater.core.orchestrator_sync import sync_orchestrator

        return sync_orchestrator(dest)


class UxNamespace:
    """产品 UX：探测 / 状态 / session / 触发（编排仍走 userspace 子进程）。"""

    @staticmethod
    def probe() -> Dict[str, Any]:
        from core.infra.updater.core.upgrade_ux import probe_update

        return probe_update()

    @staticmethod
    def status() -> Dict[str, Any]:
        from core.infra.updater.core.upgrade_ux import get_status

        return get_status()

    @staticmethod
    def save_session(
        *,
        route: str = "",
        strategy_key: str = "",
        target_version: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        from core.infra.updater.core.upgrade_ux import save_session

        return save_session(
            route=route,
            strategy_key=strategy_key,
            target_version=target_version,
            extra=extra,
        )

    @staticmethod
    def load_session() -> Optional[Dict[str, Any]]:
        from core.infra.updater.core.upgrade_ux import load_session

        return load_session()

    @staticmethod
    def clear_session() -> None:
        from core.infra.updater.core.upgrade_ux import clear_session

        clear_session()

    @staticmethod
    def consume_completion() -> Optional[Dict[str, Any]]:
        from core.infra.updater.core.upgrade_ux import consume_completion

        return consume_completion()

    @staticmethod
    def start(*, session: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        from core.infra.updater.core.upgrade_ux import start_upgrade

        return start_upgrade(session=session)

    @staticmethod
    def preferred_ui_entry_path(*, fallback: str = "/strategy-design") -> str:
        from core.infra.updater.core.upgrade_ux import preferred_ui_entry_path

        return preferred_ui_entry_path(fallback=fallback)


class Updater:
    """升级门面：扩展点 + userspace 同步 + UX 支撑。"""

    data_scripts = DataScriptsNamespace()
    post_upgrade = PostUpgradeNamespace()
    runtime = RuntimeNamespace
    ux = UxNamespace
    types = TypesNamespace


__all__ = ["Updater"]
