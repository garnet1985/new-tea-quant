"""系统 contract loader 取表 / 日频窗查询（经 DM ``get_table``，不经 domain service）。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from core.infra.utils import Utils
from core.modules.data_manager import DataManager


def system_table(table_name: str) -> Any:
    """返回已绑定默认库的 Model（表注册仍由 DataManager 负责）。"""
    return DataManager().get_table(table_name)


def load_stock_date_range(
    table_name: str,
    stock_id: str,
    *,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    id_field: str = "id",
) -> List[Dict[str, Any]]:
    """按实体 id + 可选日期窗读日频表行。"""
    model = system_table(table_name)
    conditions = [f"{id_field} = %s"]
    params: list[Any] = [stock_id]
    start = (
        Utils.date.normalize(start_date, fmt=Utils.date.FMT_YYYYMMDD)
        if start_date
        else None
    )
    end = (
        Utils.date.normalize(end_date, fmt=Utils.date.FMT_YYYYMMDD) if end_date else None
    )
    if start:
        conditions.append("date >= %s")
        params.append(start)
    if end:
        conditions.append("date <= %s")
        params.append(end)
    return list(
        model.load(" AND ".join(conditions), tuple(params), order_by="date ASC") or []
    )


def load_stock_date_range_batch(
    table_name: str,
    stock_ids: Sequence[str],
    *,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    id_field: str = "id",
) -> Dict[str, List[Dict[str, Any]]]:
    """批量按实体 id + 可选日期窗读日频表，按 id 分组。"""
    ids = [str(x).strip() for x in stock_ids if str(x).strip()]
    if not ids:
        return {}
    model = system_table(table_name)
    start = (
        Utils.date.normalize(start_date, fmt=Utils.date.FMT_YYYYMMDD)
        if start_date
        else None
    )
    end = (
        Utils.date.normalize(end_date, fmt=Utils.date.FMT_YYYYMMDD) if end_date else None
    )
    placeholders = ",".join(["%s"] * len(ids))
    conditions = [f"{id_field} IN ({placeholders})"]
    params: list[Any] = list(ids)
    if start:
        conditions.append("date >= %s")
        params.append(start)
    if end:
        conditions.append("date <= %s")
        params.append(end)
    all_rows = model.load(
        " AND ".join(conditions),
        tuple(params),
        order_by=f"{id_field} ASC, date ASC",
    )
    result: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in ids}
    for row in all_rows or []:
        sid = str(row.get(id_field) or "").strip()
        if sid in result:
            result[sid].append(row)
    return result


def load_macro_rows(
    table_name: str,
    *,
    value_fields: Sequence[str],
    date_field: str = "date",
    order_by: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """宏观全表读取并裁到 date + value_fields（与旧 MacroService 单指标行为对齐）。"""
    model = system_table(table_name)
    rows = model.load("1=1", (), order_by=order_by or f"{date_field} ASC")
    keep = {date_field, *value_fields}
    return [{k: v for k, v in row.items() if k in keep} for row in (rows or [])]


__all__ = [
    "system_table",
    "load_stock_date_range",
    "load_stock_date_range_batch",
    "load_macro_rows",
]
