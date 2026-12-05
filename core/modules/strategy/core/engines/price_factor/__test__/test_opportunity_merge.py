"""opportunity_axis_gap / is_new_by_merge_gap。"""
from __future__ import annotations

import pytest

from core.modules.strategy.core.engines.price_factor.helpers.opportunity_merge import (
    axis_from_klines,
    is_new_by_merge_gap,
    opportunity_axis_gap,
)

pytestmark = pytest.mark.force_run


def test_axis_gap_adjacent_is_one() -> None:
    axis = ["20240201", "20240202", "20240203", "20240205"]
    assert opportunity_axis_gap("20240201", "20240202", axis) == 1
    assert opportunity_axis_gap("20240201", "20240205", axis) == 3
    assert opportunity_axis_gap("20240201", "20240201", axis) == 0


def test_axis_from_klines_keeps_order() -> None:
    rows = [{"date": "20240201"}, {"date": "20240201"}, {"date": "20240203"}]
    assert axis_from_klines(rows) == ["20240201", "20240203"]


def test_is_new_by_merge_gap_default() -> None:
    assert is_new_by_merge_gap(previous_exists=False, gap=None) is True
    assert is_new_by_merge_gap(previous_exists=True, gap=1, merge_gap=1) is False
    assert is_new_by_merge_gap(previous_exists=True, gap=2, merge_gap=1) is True
    assert is_new_by_merge_gap(previous_exists=True, gap=1, merge_gap=0) is True
    assert is_new_by_merge_gap(previous_exists=True, gap=None, merge_gap=1) is True


def test_axis_from_klines_prefers_bar_time() -> None:
    rows = [
        {"bar_time": "202501020930", "date": "20250102"},
        {"bar_time": "202501020930", "date": "20250102"},
        {"bar_time": "202501021500", "date": "20250102"},
        {"bar_time": "202501030930", "date": "20250103"},
    ]
    assert axis_from_klines(rows) == [
        "202501020930",
        "202501021500",
        "202501030930",
    ]


def test_axis_gap_8h_adjacent_same_calendar_day() -> None:
    axis = ["202501020930", "202501021500", "202501030930"]
    assert opportunity_axis_gap("202501020930", "202501021500", axis) == 1
    assert opportunity_axis_gap("202501020930", "202501030930", axis) == 2
    assert is_new_by_merge_gap(previous_exists=True, gap=1, merge_gap=1) is False


def test_axis_gap_12_digit_without_axis_is_unknown() -> None:
    assert opportunity_axis_gap("202501020930", "202501021500", []) is None
    assert opportunity_axis_gap("202501020930", "202501030930", ["20240101"]) is None
