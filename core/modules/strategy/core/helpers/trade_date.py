"""交易日投影：tick / bar 时间戳 → YYYYMMDD。

亚日轴上 ``point`` 可能是 ``YYYYMMDDHHMM``；T+N / holding / pending 只数开市日，
须先投影到交易日再与 ``open_dates`` 比较。
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence


def trade_date_of(value: Any) -> str:
    """从 as_of / point / bar 时间取出交易日 ``YYYYMMDD``。

    接受 ``20240102``、``2024-01-02``、``202401021530`` 等；无法解析则 ``""``。
    """
    raw = str(value or "").strip()
    if not raw:
        return ""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) < 8:
        return ""
    day = digits[:8]
    if not day.isdigit():
        return ""
    return day


def trade_date_from_bar(bar: Optional[dict]) -> str:
    """优先 ``trade_date``，否则 ``date`` / ``bar_time`` 投影。"""
    if not isinstance(bar, dict):
        return ""
    for key in ("trade_date", "date", "bar_time"):
        day = trade_date_of(bar.get(key))
        if day:
            return day
    return ""


def load_trade_open_dates(start: str, end: str) -> List[str]:
    """窗内开市日列表（日历 SSOT）；供 Investment，勿用 timeline.points。"""
    a = trade_date_of(start)
    b = trade_date_of(end)
    if not a or not b or a > b:
        return []
    try:
        from core.modules.data_manager import DataManager
        from core.modules.market_rules import MarketRules

        market = MarketRules.resolve_calendar_market_id()
        rows = (
            DataManager(is_verbose=False).calendar.load_open_dates(
                a, b, market=market
            )
            or []
        )
        return [trade_date_of(x) for x in rows if trade_date_of(x)]
    except Exception:
        return []


def open_dates_from_timeline(timeline: Any) -> List[str]:
    """从 Timeline 窗界加载开市日；窗界空则用 points 两端的交易日。"""
    start = str(getattr(timeline, "start", "") or "").strip()
    end = str(getattr(timeline, "end", "") or "").strip()
    points: Sequence[str] = tuple(getattr(timeline, "points", ()) or ())
    if not start and points:
        start = trade_date_of(points[0])
    if not end and points:
        end = trade_date_of(points[-1])
    dates = load_trade_open_dates(start, end)
    if dates:
        return dates
    # 无日历时退化为「points 中的唯一交易日」（日线单测 / 无 DB）
    seen: List[str] = []
    for p in points:
        d = trade_date_of(p)
        if d and (not seen or seen[-1] != d):
            seen.append(d)
    return seen


__all__ = [
    "trade_date_of",
    "trade_date_from_bar",
    "load_trade_open_dates",
    "open_dates_from_timeline",
]
