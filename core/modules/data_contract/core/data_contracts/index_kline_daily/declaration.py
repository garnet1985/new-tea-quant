"""IndexKlineDaily Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import IndexKlineDailyContract


INDEX_KLINE_DAILY_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.INDEX_KLINE_DAILY,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.INDEX_LIST,
        "display_name": loc(
            zh_hans="指数日 K 线",
            en="Index daily K-line",
            default="zh_hans",
        ),
        "unique_keys": ["term", "date"],
        "entity_keys": ["id"],
        "base_time_field": "date",
        "contract": IndexKlineDailyContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['INDEX_KLINE_DAILY_DECLARATION']
