#!/usr/bin/env python3
"""session_bars / MarketRules.session / Timeline.from_session_bars。"""

from __future__ import annotations

import pytest

from core.modules.backtest_engine.contracts import Timeline
from core.modules.market_rules import MarketRules
from core.modules.market_rules.core.session_bars import (
    expand_session_bar_times,
    is_regular_session_closed,
)


@pytest.fixture(autouse=True)
def _reset():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_expand_1d_passthrough() -> None:
    days = ["20250102", "20250103"]
    assert expand_session_bar_times(days, None, "1d") == days


def test_expand_8h_china_stamps() -> None:
    session = {
        "segments": [
            {"start": "09:30", "end": "11:30"},
            {"start": "13:00", "end": "15:00"},
        ]
    }
    out = expand_session_bar_times(["20250102"], session, "8h")
    assert out == ["202501020930", "202501021500"]


def test_china_session_on_mount() -> None:
    rules = MarketRules.mount("china_a_stock")
    sess = rules.session()
    assert sess.get("timezone") == "Asia/Shanghai"
    assert len(sess.get("segments") or []) == 2
    assert rules.timezone() == "Asia/Shanghai"


def test_timeline_from_session_bars_1d_and_8h() -> None:
    MarketRules.mount("china_a_stock")
    # 用显式开市日覆盖，避免依赖本机日历是否含窗
    days = ("20250102", "20250103")
    tl_d = Timeline.from_points(days, start="20250102", end="20250103", kind="calendar")
    from core.modules.market_rules.core.session_bars import expand_session_bar_times

    sess = MarketRules.current().session()
    pts_8h = expand_session_bar_times(tl_d.points, sess, "8h")
    tl_8 = Timeline.from_points(
        pts_8h,
        start="20250102",
        end="20250103",
        kind="clock",
        meta={"bar_interval": "8h", "open_date_count": 2},
    )
    assert tl_8.kind == "clock"
    assert len(tl_8.points) == 4
    assert tl_8.points[0] == "202501020930"
    assert tl_8.clipped().points == tl_8.points


def test_from_session_bars_loads_calendar(monkeypatch: pytest.MonkeyPatch) -> None:
    MarketRules.mount("china_a_stock")

    class _Cal:
        def load_open_dates(self, start, end, *, market=""):
            assert start == "20250102"
            assert end == "20250103"
            return ["20250102", "20250103"]

    class _Svc:
        calendar = _Cal()

    class _DM:
        def __init__(self, *a, **k):
            self.service = _Svc()

    monkeypatch.setattr("core.modules.data_manager.DataManager", _DM)
    monkeypatch.setattr(
        Timeline,
        "validate_window",
        classmethod(lambda cls, s, e: (s, e)),
    )

    tl = Timeline.from_session_bars("20250102", "20250103", bar_interval="8h")
    assert tl.kind == "clock"
    assert tl.meta.get("bar_interval") == "8h"
    assert tl.meta.get("open_date_count") == 2
    assert len(tl.points) == 4


def test_is_regular_session_closed_before_and_after_close() -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    session = {
        "timezone": "Asia/Shanghai",
        "segments": [
            {"start": "09:30", "end": "11:30"},
            {"start": "13:00", "end": "15:00"},
        ],
    }
    tz = ZoneInfo("Asia/Shanghai")
    # 2025-05-23 周五
    before = datetime(2025, 5, 23, 14, 59, tzinfo=tz)
    after = datetime(2025, 5, 23, 15, 0, tzinfo=tz)
    weekend = datetime(2025, 5, 24, 10, 0, tzinfo=tz)
    assert is_regular_session_closed(session, now=before) is False
    assert is_regular_session_closed(session, now=after) is True
    assert is_regular_session_closed(session, now=weekend) is True
    assert MarketRules.mount("china_a_stock").is_regular_session_closed(now=after) is True
