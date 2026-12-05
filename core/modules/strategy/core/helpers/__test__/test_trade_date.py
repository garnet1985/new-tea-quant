"""trade_date_of / 日计数投影。"""

from __future__ import annotations

from core.modules.strategy.core.helpers.trade_date import (
    trade_date_from_bar,
    trade_date_of,
)
from core.modules.strategy.core.engines.shared.data_class.investment.investment import (
    Investment,
)


def test_trade_date_of_variants() -> None:
    assert trade_date_of("20240102") == "20240102"
    assert trade_date_of("2024-01-02") == "20240102"
    assert trade_date_of("202401021530") == "20240102"
    assert trade_date_of("20240102 15:30") == "20240102"
    assert trade_date_of("") == ""
    assert trade_date_of("abc") == ""


def test_trade_date_from_bar() -> None:
    assert trade_date_from_bar({"trade_date": "20240103", "date": "20240102"}) == "20240103"
    assert trade_date_from_bar({"date": "20240102"}) == "20240102"
    assert trade_date_from_bar({"bar_time": "202401021500"}) == "20240102"


def test_open_days_inclusive_with_intraday_as_of() -> None:
    opens = ("20240102", "20240103", "20240104", "20240105")
    day = Investment._open_days_inclusive("20240102", "20240104", opens)
    tick = Investment._open_days_inclusive("20240102", "202401041500", opens)
    assert day == 3
    assert tick == day
    assert Investment._settlement_days_held("20240102", "202401041030", opens) == 2
