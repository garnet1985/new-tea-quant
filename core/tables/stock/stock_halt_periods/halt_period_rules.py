"""停牌区间判定（与数据源无关；仅认 start_date / end_date）。"""

from __future__ import annotations

from typing import Any, Dict


def normalize_yyyymmdd(value: Any) -> str:
    """接受 ``YYYYMMDD`` / 分隔日 / 更长事件戳；日历粒度只取前 8 位。"""
    text = "".join(ch for ch in str(value or "").strip() if ch.isdigit())
    return text[:8] if len(text) >= 8 else ""


def is_active_on(period: Dict[str, Any], trade_date: str) -> bool:
    """``start_date <= trade_date <= end_date``；``end_date`` 空表示仍停牌。"""
    d = normalize_yyyymmdd(trade_date)
    if not d:
        return False
    start = normalize_yyyymmdd(period.get("start_date"))
    if not start or d < start:
        return False
    end = normalize_yyyymmdd(period.get("end_date"))
    if end and d > end:
        return False
    return True


def period_overlaps_window(
    period: Dict[str, Any],
    window_start: str,
    window_end: str,
) -> bool:
    start = normalize_yyyymmdd(window_start)
    end = normalize_yyyymmdd(window_end)
    if not start or not end:
        return False
    row_start = normalize_yyyymmdd(period.get("start_date"))
    if not row_start or row_start > end:
        return False
    row_end = normalize_yyyymmdd(period.get("end_date"))
    if row_end and row_end < start:
        return False
    return True


def overlapping_window_sql(
    *,
    start_col: str = "start_date",
    end_col: str = "end_date",
    placeholder: str = "%s",
) -> str:
    """与 ``[window_start, window_end]`` 相交；绑定顺序 ``(window_end, window_start)``。"""
    return (
        f"{start_col} <= {placeholder} AND "
        f"({end_col} IS NULL OR {end_col} = '' OR {end_col} >= {placeholder})"
    )


__all__ = [
    "normalize_yyyymmdd",
    "is_active_on",
    "period_overlaps_window",
    "overlapping_window_sql",
]
