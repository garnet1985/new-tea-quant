#!/usr/bin/env python3
"""period_provider：只消费注入快照，不读 DataManager。"""

from __future__ import annotations

import pytest

from core.modules.market_rules import MarketRules
from core.modules.market_rules.core.period_provider import build_period_provider


@pytest.fixture(autouse=True)
def _reset_mount():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_mount_does_not_install_period_provider() -> None:
    MarketRules.mount("china_a_stock")
    assert MarketRules.period_provider() is None


def test_ipo_no_limit_from_injected_snapshots() -> None:
    MarketRules.mount("china_a_stock")
    MarketRules.set_period_provider(
        build_period_provider(
            list_date_by_stock={
                "688001.SH": "20240102",
                "600000.SH": "20200101",
            },
            open_dates=[
                "20240102",
                "20240103",
                "20240104",
                "20240105",
                "20240108",
                "20240109",
            ],
        )
    )
    rules = MarketRules.current()
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240102") == 0.0
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240108") == 0.0
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240109") == 0.2
    assert rules.get_limit_ratio_for_stock("600000.SH", as_of_date="20240102") == 0.1


def test_ipo_window_respects_list_date_from() -> None:
    MarketRules.mount("china_a_stock")
    MarketRules.set_period_provider(
        build_period_provider(
            list_date_by_stock={
                "300001.SZ": "20190603",
                "300999.SZ": "20200824",
                "600001.SH": "20230410",
            },
            open_dates=["20190603", "20200824", "20230410"],
        )
    )
    rules = MarketRules.current()
    assert rules.get_limit_ratio_for_stock("300001.SZ", as_of_date="20190603") == 0.1
    assert rules.get_limit_ratio_for_stock("300999.SZ", as_of_date="20200824") == 0.0
    assert rules.get_limit_ratio_for_stock("600001.SH", as_of_date="20230410") == 0.0


def test_custom_period_provider_survives_mount() -> None:
    def _custom(stock_id, date, data_key, tag_id):
        return stock_id == "X" and date == "20240101"

    MarketRules.set_period_provider(_custom)
    MarketRules.mount("us_stock")
    assert MarketRules.period_provider() is _custom


def test_halt_from_injected_rows() -> None:
    MarketRules.mount("china_a_stock")
    MarketRules.set_period_provider(
        build_period_provider(
            halt_rows_by_stock={
                "600000.SH": [
                    {
                        "stock_id": "600000.SH",
                        "start_date": "20240105",
                        "end_date": "20240105",
                    }
                ],
            },
        )
    )
    rules = MarketRules.current()
    assert not rules.is_tradable("600000.SH", "20240105", side="enter")
    assert rules.is_tradable("600000.SH", "20240106", side="enter")
    assert rules.is_tradable("600001.SH", "20240105", side="enter")


def test_halt_checker_preferred() -> None:
    MarketRules.mount("china_a_stock")

    def _halted(sid: str, day: str) -> bool:
        return sid == "600000.SH" and day == "20240105"

    MarketRules.set_period_provider(build_period_provider(halt_checker=_halted))
    rules = MarketRules.current()
    assert not rules.is_tradable("600000.SH", "20240105", side="enter")
    assert rules.is_tradable("600000.SH", "20240106", side="enter")
