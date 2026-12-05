"""StockIndicatorsDaily Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import StockIndicatorsDailyContract


STOCK_INDICATORS_DAILY_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.STOCK_INDICATORS_DAILY,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.STOCK_LIST,
        "display_name": loc(
            zh_hans="股票日频指标（PE/PB/市值）",
            en="Stock daily indicators (PE/PB/market cap)",
            default="zh_hans",
        ),
        "unique_keys": ["date"],
        "entity_keys": ["id", "stock_id"],
        "base_time_field": "date",
        "contract": StockIndicatorsDailyContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['STOCK_INDICATORS_DAILY_DECLARATION']
