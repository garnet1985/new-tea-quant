"""Stock KLine Declarations（daily/weekly/monthly，meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from ..data_keys import SYS_DATA_KEY
from .contract import StockKlineContract


_KLINE_META_COMMON = {
    "type": "time_series",
    "scope": "per_entity",
    "list_data_key": SYS_DATA_KEY.STOCK_LIST,
    "unique_keys": ["date"],
    "entity_keys": ["stock_id", "id"],
    "base_time_field": "date",
    "contract": StockKlineContract,
}


STOCK_KLINE_DAILY_DECLARATION: Dict[str, Any] = {
    "meta": {
        **_KLINE_META_COMMON,
        "key": SYS_DATA_KEY.STOCK_KLINE_DAILY,
        "display_name": "股票日K线",
        "description": "股票日K线：顶层前复权 OHLC，行内 raw / hfq / adj_factor",
    },
    "specific": {},
}

STOCK_KLINE_WEEKLY_DECLARATION: Dict[str, Any] = {
    "meta": {
        **_KLINE_META_COMMON,
        "key": SYS_DATA_KEY.STOCK_KLINE_WEEKLY,
        "display_name": "股票周K线",
        "description": "股票周K线：顶层前复权 OHLC，行内 raw / hfq / adj_factor",
    },
    "specific": {},
}

STOCK_KLINE_MONTHLY_DECLARATION: Dict[str, Any] = {
    "meta": {
        **_KLINE_META_COMMON,
        "key": SYS_DATA_KEY.STOCK_KLINE_MONTHLY,
        "display_name": "股票月K线",
        "description": "股票月K线：顶层前复权 OHLC，行内 raw / hfq / adj_factor",
    },
    "specific": {},
}


__all__ = [
    "STOCK_KLINE_DAILY_DECLARATION",
    "STOCK_KLINE_WEEKLY_DECLARATION",
    "STOCK_KLINE_MONTHLY_DECLARATION",
]
