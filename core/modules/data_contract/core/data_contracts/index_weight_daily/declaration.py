"""IndexWeightDaily Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from ..data_keys import SYS_DATA_KEY
from .contract import IndexWeightDailyContract


INDEX_WEIGHT_DAILY_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.INDEX_WEIGHT_DAILY,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.INDEX_LIST,
        "display_name": "指数日频成分权重",
        "unique_keys": ["date", "stock_id"],
        "entity_keys": ["id"],
        "base_time_field": "date",
        "contract": IndexWeightDailyContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['INDEX_WEIGHT_DAILY_DECLARATION']