"""Developer CLI public namespace (``Cli.dev``)."""

from __future__ import annotations

from typing import Any, Dict


class DevNamespace:
    """Developer / ops CLI (``devcli.py``)."""

    @staticmethod
    def main(argv: list[str] | None = None) -> int:
        from core.modules.cli.dev.main import DevRunner

        return DevRunner.main(argv)

    @staticmethod
    def run_temp_cleanup(
        *,
        clear_backtest_results: bool = False,
        clear_scan_results: bool = False,
        clear_userspace_ntq: bool = False,
        clear_static_packages: bool = False,
    ) -> Dict[str, Any]:
        """设置页 / 跨模块清理入口（勿深导入 ``dev.scripts.temp_cleanup``）。"""
        from core.modules.cli.dev.scripts.temp_cleanup import TempCleanup

        return TempCleanup.run(
            clear_backtest_results=clear_backtest_results,
            clear_scan_results=clear_scan_results,
            clear_userspace_ntq=clear_userspace_ntq,
            clear_static_packages=clear_static_packages,
        )
