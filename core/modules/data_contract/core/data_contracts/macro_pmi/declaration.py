"""MacroPmi Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import MacroPmiContract


MACRO_PMI_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.MACRO_PMI,
        "type": "time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="PMI（采购经理指数）",
            en="PMI (Purchasing Managers' Index)",
            default="zh_hans",
        ),
        "unique_keys": ["date"],
        "base_time_field": "date",
        "contract": MacroPmiContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['MACRO_PMI_DECLARATION']
