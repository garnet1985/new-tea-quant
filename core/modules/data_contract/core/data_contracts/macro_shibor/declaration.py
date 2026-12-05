"""MacroShibor Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Any, Dict

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import MacroShiborContract


MACRO_SHIBOR_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.MACRO_SHIBOR,
        "type": "time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="宏观 Shibor",
            en="Macro Shibor",
            default="zh_hans",
        ),
        "unique_keys": ["date"],
        "base_time_field": "date",
        "contract": MacroShiborContract,
    },
    "specific": {},
}


__all__ = ["MACRO_SHIBOR_DECLARATION"]
