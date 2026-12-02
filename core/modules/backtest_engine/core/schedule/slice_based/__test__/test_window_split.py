"""window_split：按开市日切 clock 轴。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.backtest_engine.core.schedule.slice_based.window_split import (
    end_index_for_open_days,
    group_indices_by_trade_date,
    split_windows_by_open_days,
)


def test_group_and_split_daily() -> None:
    points = ["20250102", "20250103", "20250106", "20250107"]
    assert group_indices_by_trade_date(points) == [(0, 0), (1, 1), (2, 2), (3, 3)]
    assert split_windows_by_open_days(points, 2) == [(0, 1), (2, 3)]


def test_group_and_split_8h() -> None:
    points = [
        "202501020930",
        "202501021500",
        "202501030930",
        "202501031500",
        "202501060930",
    ]
    assert group_indices_by_trade_date(points) == [(0, 1), (2, 3), (4, 4)]
    assert split_windows_by_open_days(points, 2) == [(0, 3), (4, 4)]
    assert end_index_for_open_days(points, 0, 2) == 3
    assert end_index_for_open_days(points, 2, 1) == 3
