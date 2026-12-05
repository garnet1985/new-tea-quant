"""MacroLpr Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import MacroLprContract


MACRO_LPR_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.MACRO_LPR,
        "type": "time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="宏观 LPR",
            en="Macro LPR",
            default="zh_hans",
        ),
        "unique_keys": ["date"],
        "base_time_field": "date",
        "contract": MacroLprContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['MACRO_LPR_DECLARATION']
