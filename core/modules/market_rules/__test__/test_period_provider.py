#!/usr/bin/env python3
"""默认 period_provider：IPO 窗口推导。"""

from __future__ import annotations

import pytest

from core.modules.market_rules import MarketRules


@pytest.fixture(autouse=True)
def _reset_mount():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_mount_installs_default_period_provider() -> None:
    MarketRules.mount("china_a_stock")
    assert MarketRules.period_provider() is not None


def test_ipo_no_limit_from_list_date(monkeypatch: pytest.MonkeyPatch) -> None:
    class _List:
        def load_single(self, stock_id: str):
            if stock_id == "688001.SH":
                return {"id": stock_id, "list_date": "20240102"}
            return {"id": stock_id, "list_date": "20200101"}

    class _Cal:
        def load_open_dates(self, start, end, *, market=""):
            assert market == "SSE"
            return [
                "20240102",
                "20240103",
                "20240104",
                "20240105",
                "20240108",
                "20240109",
            ]

    class _Stock:
        list = _List()

    class _DM:
        def __init__(self, *a, **k):
            self.stock = _Stock()
            self.calendar = _Cal()

    monkeypatch.setattr("core.modules.data_manager.DataManager", _DM)

    MarketRules.mount("china_a_stock")
    rules = MarketRules.current()
    # 前 5 个开市日：01/02..01/08
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240102") == 0.0
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240108") == 0.0
    # 第 6 个开市日恢复科创 20%
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240109") == 0.2
    # 主板这只上市早于注册制，没有 5 日无涨跌幅
    assert rules.get_limit_ratio_for_stock("600000.SH", as_of_date="20240102") == 0.1


def test_ipo_window_respects_list_date_from(monkeypatch: pytest.MonkeyPatch) -> None:
    class _List:
        def load_single(self, stock_id: str):
            dates = {
                "300001.SZ": "20190603",
                "300999.SZ": "20200824",
                "600001.SH": "20230410",
            }
            return {"id": stock_id, "list_date": dates.get(stock_id, "")}

    class _Cal:
        def load_open_dates(self, start, end, *, market=""):
            _ = market
            if str(start).startswith("2019"):
                return ["20190603"]
            if str(start).startswith("202008"):
                return ["20200824"]
            return ["20230410"]

    class _Stock:
        list = _List()

    class _DM:
        def __init__(self, *a, **k):
            self.stock = _Stock()
            self.calendar = _Cal()

    monkeypatch.setattr("core.modules.data_manager.DataManager", _DM)
    MarketRules.mount("china_a_stock")
    rules = MarketRules.current()
    # 改革前上市的创业板，首日仍有涨跌幅
    assert rules.get_limit_ratio_for_stock("300001.SZ", as_of_date="20190603") == 0.1
    # 注册制后上市的创业板，上市当日无涨跌幅
    assert rules.get_limit_ratio_for_stock("300999.SZ", as_of_date="20200824") == 0.0
    # 主板注册制首批上市当日无涨跌幅
    assert rules.get_limit_ratio_for_stock("600001.SH", as_of_date="20230410") == 0.0


def test_custom_period_provider_not_overwritten() -> None:
    def _custom(stock_id, date, data_key, tag_id):
        return stock_id == "X" and date == "20240101"

    MarketRules.set_period_provider(_custom)
    MarketRules.mount("us_stock")
    assert MarketRules.period_provider() is _custom


def test_halt_from_table(monkeypatch: pytest.MonkeyPatch) -> None:
    class _HaltModel:
        def load_by_stock(self, stock_id: str):
            if stock_id == "600000.SH":
                return [{"stock_id": stock_id, "start_date": "20240105", "end_date": "20240105"}]
            return []

    class _DM:
        def __init__(self, *a, **k):
            pass

        def get_table(self, name: str):
            assert name == "sys_data_stock_halt_periods"
            return _HaltModel()

    monkeypatch.setattr("core.modules.data_manager.DataManager", _DM)

    MarketRules.mount("china_a_stock")
    rules = MarketRules.current()
    assert not rules.is_tradable("600000.SH", "20240105", side="enter")
    assert rules.is_tradable("600000.SH", "20240106", side="enter")
    assert rules.is_tradable("600001.SH", "20240105", side="enter")
