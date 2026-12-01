"""StockHaltPeriods Declaration。"""

from __future__ import annotations

from typing import Any, Dict

from ..data_keys import SYS_DATA_KEY
from .contract import StockHaltPeriodsContract
from .issued import StockHaltPeriodsIssued


STOCK_HALT_PERIODS_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.STOCK_HALT_PERIODS,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.STOCK_LIST,
        "display_name": "股票停牌时段",
        "description": "sys_data_stock_halt_periods；区间时序；供 trading_halt / is_tradable",
        "unique_keys": ["start_date"],
        "entity_keys": ["stock_id"],
        "base_time_field": "start_date",
        "contract": StockHaltPeriodsContract,
        "issued_class": StockHaltPeriodsIssued,
    },
    "specific": {},
}


__all__ = ["STOCK_HALT_PERIODS_DECLARATION"]
