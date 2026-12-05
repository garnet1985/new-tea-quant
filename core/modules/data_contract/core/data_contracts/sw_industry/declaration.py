"""申万行业分类与一级行业列表。"""
from __future__ import annotations

from typing import Any, Dict

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import SwIndustryListContract, SwIndustryContract


SW_INDUSTRY_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.SW_INDUSTRY,
        "type": "non_time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="申万行业分类",
            en="Shenwan industry classification",
            default="zh_hans",
        ),
        "description": loc(
            zh_hans="sys_data_sw_industry，申万 2021 一、二、三级分类树",
            en="sys_data_sw_industry, Shenwan 2021 L1/L2/L3 classification tree",
            default="zh_hans",
        ),
        "unique_keys": ["id"],
        "contract": SwIndustryContract,
    },
    "specific": {},
}

SW_INDUSTRY_LIST_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.SW_INDUSTRY_LIST,
        "type": "non_time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="申万一级行业列表",
            en="Shenwan L1 industry list",
            default="zh_hans",
        ),
        "description": loc(
            zh_hans="有日线的实体：一级行业，外加申万 A 指 801003.SI",
            en="Entities with daily bars: L1 industries, plus Shenwan A-share index 801003.SI",
            default="zh_hans",
        ),
        "unique_keys": ["id"],
        "contract": SwIndustryListContract,
    },
    "specific": {},
}


__all__ = ["SW_INDUSTRY_DECLARATION", "SW_INDUSTRY_LIST_DECLARATION"]
