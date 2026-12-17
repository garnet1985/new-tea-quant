#!/usr/bin/env python3
"""market_rules_providers：从已 load 快照注入 lot / period provider。"""

from __future__ import annotations

import pytest

from core.modules.market_rules import MarketRules
from core.modules.strategy.core.helpers.market_rules_providers import (
    install_market_rules_providers_from_loaded,
    install_market_rules_providers_standalone,
)


@pytest.fixture(autouse=True)
def _reset_mount():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_from_loaded_installs_lot_and_period() -> None:
    MarketRules.mount("china_a_stock")
    install_market_rules_providers_from_loaded(
        global_data={
            "stock.list": [
                {"id": "688001.SH", "list_date": "20240102"},
                {"id": "600000.SH", "list_date": "20200101"},
            ],
            "trade.calendar": [
                {"date": "20240102"},
                {"date": "20240103"},
                {"date": "20240104"},
                {"date": "20240105"},
                {"date": "20240108"},
                {"date": "20240109"},
            ],
        },
        entity_contracts={},
    )
    assert MarketRules.lot_field_provider() is not None
    rules = MarketRules.current()
    # IPO 窗来自注入快照
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240102") == 0.0
    assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20240109") == 0.2


def test_standalone_without_mount_is_noop() -> None:
    install_market_rules_providers_standalone(entity_ids=["600000.SH"])
    assert MarketRules.period_provider() is None
    assert MarketRules.lot_field_provider() is None


def test_standalone_loads_once_and_installs(monkeypatch: pytest.MonkeyPatch) -> None:
    MarketRules.mount("china_a_stock")

    class _Contract:
        def __init__(self, data):
            self._data = data

        def get_data(self):
            return self._data

    class _Halt:
        def load_batch(self, ids, params):
            assert "600000.SH" in ids
            return {"600000.SH": [{"stock_id": "600000.SH", "start_date": "20240105", "end_date": "20240105"}]}

    calls = []

    def _issue(key, runtime=None, fill_in_data=False):
        calls.append(key)
        if key == "stock.list":
            return _Contract([{"id": "600000.SH", "list_date": "20200101"}])
        if key == "trade.calendar":
            return _Contract([{"date": "20240105"}])
        if key == "stock.halt_periods":
            assert fill_in_data is False
            return _Halt()
        raise AssertionError(key)

    monkeypatch.setattr(
        "core.modules.strategy.core.helpers.market_rules_providers.ContractIssuer",
        type(
            "CI",
            (),
            {
                "issue": staticmethod(
                    lambda key, runtime=None, fill_in_data=False: _issue(
                        key, runtime, fill_in_data
                    )
                )
            },
        ),
    )
    install_market_rules_providers_standalone(
        entity_ids=["600000.SH"], start="20240101", end="20240131"
    )
    # stock.list 只 load 一次
    assert calls.count("stock.list") == 1
    rules = MarketRules.current()
    assert not rules.is_tradable("600000.SH", "20240105", side="exit")
    assert rules.is_tradable("600000.SH", "20240108", side="exit")
