"""按 ``bar_interval`` 解析 BE 推进轴（与 ``data.base`` 解耦）。"""

from __future__ import annotations

import re
from typing import Any, Optional

from core.modules.backtest_engine.contracts import Timeline

# ``Nm`` / ``Nh`` / ``Nd``（正整数）；``daily`` 等别名归一为 ``1d``
_INTERVAL_SHAPE = re.compile(r"^(\d+)(m|h|d)$", re.IGNORECASE)


def normalize_bar_interval(raw: Any) -> str:
    t = str(raw or "1d").strip().lower() or "1d"
    if t in ("d", "day", "daily"):
        return "1d"
    return t


def is_known_bar_interval(interval: str) -> bool:
    """形态合法即可：正整数 + m|h|d。轴能否生成取决于 market_rules session。"""
    t = normalize_bar_interval(interval)
    m = _INTERVAL_SHAPE.match(t)
    if not m:
        return False
    return int(m.group(1)) > 0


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
