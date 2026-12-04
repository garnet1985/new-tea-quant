"""StockStPeriods Declaration。"""

from __future__ import annotations

from typing import Any, Dict

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .issued import StockStPeriodsIssued
from .contract import StockStPeriodsContract


STOCK_ST_PERIODS_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.STOCK_ST_PERIODS,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.STOCK_LIST,
        "display_name": loc(
            zh_hans="股票 ST / *ST 警示时段",
            en="Stock ST / *ST warning periods",
            default="zh_hans",
        ),
        "description": loc(
            zh_hans="sys_data_stock_st_periods；区间时序；供涨跌停 status_tags 与风控查询",
            en="sys_data_stock_st_periods; interval time series; for limit-up/down status_tags and risk queries",
            default="zh_hans",
        ),
        "unique_keys": ["st_level", "start_date"],
        "entity_keys": ["stock_id"],
        "base_time_field": "start_date",
        "contract": StockStPeriodsContract,
        "issued_class": StockStPeriodsIssued,
    },
    "specific": {},
}


__all__ = ["STOCK_ST_PERIODS_DECLARATION"]
