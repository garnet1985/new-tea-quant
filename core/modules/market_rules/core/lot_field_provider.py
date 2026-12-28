#!/usr/bin/env python3
"""手数字段查找：只消费调用方注入的 ``stock.list`` 快照，不读库。

``instrument_maps.lot.source=data`` 时，MarketRuleset 问
``MarketRules.lot_field_provider()``；strategy 一次 load 后注入。
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence


def build_lot_field_provider(
    stock_list: Optional[Sequence[Any]] = None,
    *,
    default_field: str = "board_lot",
) -> Any:
    """由已载入的股票列表构造 ``(stock_id, field) -> value | None``。"""
    field0 = str(default_field or "board_lot").strip() or "board_lot"
    by_id: Dict[str, Mapping[str, Any]] = {}
    for row in stock_list or []:
        if not isinstance(row, Mapping):
            continue
        sid = str(row.get("id") or "").strip()
        if sid:
            by_id[sid] = row

    def _lookup(stock_id: str, field_name: str = "") -> Optional[Any]:
        row = by_id.get(str(stock_id or "").strip())
        if not row:
            return None
        key = str(field_name or field0).strip() or field0
        val = row.get(key)
        if val is None or val == "":
            return None
        return val

    return _lookup


__all__ = ["build_lot_field_provider"]
