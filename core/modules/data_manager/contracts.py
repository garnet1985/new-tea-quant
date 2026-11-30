"""Data manager 跨模块公开类型与少量跨域辅助符号。"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from core.modules.data_manager.core.data_services.stock.sub_services.tag_service import (
    TagDataService,
    TagDbUnavailable,
)


class BaseTableNames(Enum):
    """与 ``core/tables`` schema.name 对齐的常用 ``sys_*``（运行时以 discovery 为准）。"""

    STOCK_KLINES = "sys_data_stock_klines"
    ADJ_FACTOR_EVENTS = "sys_data_adj_factor_events"
    STOCK_LIST = "sys_data_stock_list"


def normalize_delist_date(raw: Any) -> Optional[str]:
    """将源数据占位退市日（0 / 0.0）视为未退市；``DataManager.normalize_delist_date`` 入口。"""
    s = str(raw or "").strip()
    if not s or s.lower() in ("none", "nan", "0", "0.0"):
        return None
    return s


__all__ = [
    "BaseTableNames",
    "TagDataService",
    "TagDbUnavailable",
    "normalize_delist_date",
]
