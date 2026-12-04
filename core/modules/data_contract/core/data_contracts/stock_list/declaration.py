"""StockList Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import StockListContract


STOCK_LIST_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.STOCK_LIST,
        "type": "non_time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="股票列表",
            en="Stock list",
            default="zh_hans",
        ),
        "unique_keys": ["id"],
        "contract": StockListContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['STOCK_LIST_DECLARATION']
