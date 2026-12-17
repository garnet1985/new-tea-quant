#!/usr/bin/env python3
"""lot_field_provider：只消费注入的 stock.list 快照。"""

from __future__ import annotations

import pytest

from core.modules.market_rules import MarketRules
from core.modules.market_rules.core.lot_field_provider import build_lot_field_provider


@pytest.fixture(autouse=True)
def _reset_mount():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_mount_does_not_install_lot_provider() -> None:
    MarketRules.mount("hong_kong")
    assert MarketRules.lot_field_provider() is None


def test_lot_from_injected_stock_list() -> None:
    MarketRules.mount("hong_kong")
    MarketRules.set_lot_field_provider(
        build_lot_field_provider(
            [
                {"id": "9999.HK", "board_lot": 500},
                {"id": "0001.HK", "board_lot": ""},
            ]
        )
    )
    rules = MarketRules.current()
    assert rules.resolve_lot_size("9999.HK").min_lot == 500
    # 无 board_lot → default 100；overrides 仍优先
    assert rules.resolve_lot_size("0001.HK").min_lot == 100
    assert rules.resolve_lot_size("0005.HK").min_lot == 400
