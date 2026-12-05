"""申万一级行业日线。"""
from __future__ import annotations

from typing import Any, Dict

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import SwIndustryKlineDailyContract


SW_INDUSTRY_KLINE_DAILY_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.SW_INDUSTRY_KLINE_DAILY,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.SW_INDUSTRY_LIST,
        "display_name": loc(
            zh_hans="申万一级行业日线",
            en="Shenwan L1 industry daily bars",
            default="zh_hans",
        ),
        "description": loc(
            zh_hans="sys_data_sw_industry_kline。成交量是万股，成交额和市值是万元",
            en="sys_data_sw_industry_kline. Volume in 10k shares; amount and market cap in 10k CNY",
            default="zh_hans",
        ),
        "unique_keys": ["date"],
        "entity_keys": ["id"],
        "base_time_field": "date",
        "contract": SwIndustryKlineDailyContract,
    },
    "specific": {},
}


__all__ = ["SW_INDUSTRY_KLINE_DAILY_DECLARATION"]
