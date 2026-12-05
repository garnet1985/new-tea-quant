"""StockHaltPeriodsIssued — 查询某股某日是否停牌。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.data_contract.core.base.base_time_series_contract import (
    BaseTimeSeriesContract,
)
from core.tables.stock.stock_halt_periods.halt_period_rules import is_active_on


class StockHaltPeriodsIssued(BaseTimeSeriesContract):
    """停牌时段 contract：稀疏区间；主路径 ``is_halted_on``。"""

    def get_base_time_field(self) -> Optional[str]:
        if self.runtime.base_time_field:
            return self.runtime.base_time_field
        return "start_date"

    def periods_for(self, entity_id: str) -> List[Dict[str, Any]]:
        eid = str(entity_id or "").strip()
        if not eid:
            return []
        raw = self.get_entity_data(eid)
        if raw is None:
            return []
        if isinstance(raw, list):
            return list(raw)
        return []

    def is_halted_on(self, entity_id: str, trade_date: str) -> bool:
        """某日是否落在任一停牌区间内。"""
        return any(
            is_active_on(row, trade_date) for row in self.periods_for(entity_id)
        )


__all__ = ["StockHaltPeriodsIssued"]
