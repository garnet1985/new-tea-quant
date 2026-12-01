"""按 ``bar_interval`` 解析 BE 推进轴（与 ``data.base`` 解耦）。"""

from __future__ import annotations

from typing import Any, Optional

from core.modules.backtest_engine.contracts import Timeline

# Wave：先认日线与 lab 8h；其它 interval 随后扩
_KNOWN_BAR_INTERVALS = frozenset({"1d", "d", "day", "daily", "8h"})


def normalize_bar_interval(raw: Any) -> str:
    t = str(raw or "1d").strip().lower() or "1d"
    if t in ("d", "day", "daily"):
        return "1d"
    return t


def is_known_bar_interval(interval: str) -> bool:
    return normalize_bar_interval(interval) in _KNOWN_BAR_INTERVALS


def resolve_run_timeline(
    start: str,
    end: str,
    *,
    bar_interval: str = "1d",
    market: str = "",
    session: Optional[dict] = None,
) -> Timeline:
    """``1d`` → 日历开市日轴；亚日 → ``Timeline.from_session_bars``。"""
    interval = normalize_bar_interval(bar_interval)
    if interval == "1d":
        return Timeline.from_calendar_window(start, end, market=market)
    return Timeline.from_session_bars(
        start,
        end,
        bar_interval=interval,
        market=market,
        session=session,
    )


__all__ = [
    "normalize_bar_interval",
    "is_known_bar_interval",
    "resolve_run_timeline",
]
