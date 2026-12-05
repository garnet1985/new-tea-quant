"""MacroGdp Declaration（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

from typing import Dict, Any

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import MacroGdpContract


MACRO_GDP_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.MACRO_GDP,
        "type": "time_series",
        "scope": "global",
        "display_name": loc(
            zh_hans="宏观 GDP",
            en="Macro GDP",
            default="zh_hans",
        ),
        "unique_keys": ["quarter"],
        "base_time_field": "quarter",
        "contract": MacroGdpContract,
    },
    # runtime 在声明里不需要，运行时注入
    "specific": {},
}


__all__ = ['MACRO_GDP_DECLARATION']
