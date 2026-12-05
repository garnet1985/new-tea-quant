"""Workbench snapshot UI 读模型 — 磁盘层经 Strategy 门面，此处只做 result_report hydrate。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.strategy import Strategy

from core.bff.APIs.strategy.helpers.report_hydrate import (
    hydrate_workbench_result_report,
)


class WorkbenchSnapshots:
    """BFF：Strategy 磁盘 snapshot + UI hydrate（不继承 strategy.core）。"""

    @classmethod
    def parse_version_id(cls, version_id: str) -> Optional[int]:
        return Strategy.parse_workbench_version_id(version_id)

    @classmethod
    def fetch_latest(cls, strategy_name: str) -> Optional[Dict[str, Any]]:
        row = Strategy.fetch_workbench_latest(strategy_name)
        return cls._hydrate(strategy_name, row)

    @classmethod
    def fetch_by_version(
        cls,
        strategy_name: str,
        version: int,
    ) -> Optional[Dict[str, Any]]:
        row = Strategy.fetch_workbench_by_version(strategy_name, int(version))
        return cls._hydrate(strategy_name, row)

    @classmethod
    def list_dropdown(
        cls,
        strategy_name: str,
        *,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        return Strategy.list_workbench_versions(strategy_name, limit=limit)

    @classmethod
    def ui_flags(cls, strategy_name: str, row: Dict[str, Any]) -> Dict[str, bool]:
        return Strategy.workbench_ui_flags(strategy_name, row)

    @classmethod
    def _hydrate(
        cls,
        strategy_name: str,
        row: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if row is None:
            return None
        out = dict(row)
        rr = out.get("result_report") or out.get("reports") or {}
        if isinstance(rr, dict):
            out["result_report"] = hydrate_workbench_result_report(
                strategy_name,
                rr,
                workbench_version=int(out.get("version") or 0),
            )
        return out


__all__ = ["WorkbenchSnapshots"]
