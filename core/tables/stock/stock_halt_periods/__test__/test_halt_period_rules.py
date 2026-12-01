"""halt_period_rules 区间判定。"""

from core.tables.stock.stock_halt_periods.halt_period_rules import (
    is_active_on,
    period_overlaps_window,
)


def test_is_active_on_closed_and_open() -> None:
    closed = {"start_date": "20240102", "end_date": "20240105"}
    assert is_active_on(closed, "20240102")
    assert is_active_on(closed, "20240105")
    assert not is_active_on(closed, "20240101")
    assert not is_active_on(closed, "20240106")

    open_end = {"start_date": "20240108", "end_date": None}
    assert is_active_on(open_end, "20240108")
    assert is_active_on(open_end, "20241231")
    assert not is_active_on(open_end, "20240107")


def test_period_overlaps_window() -> None:
    row = {"start_date": "20240101", "end_date": "20240110"}
    assert period_overlaps_window(row, "20240105", "20240120")
    assert not period_overlaps_window(row, "20240111", "20240120")
