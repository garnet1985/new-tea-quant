"""FeeCalculator 从 MarketRules 解析。"""

from __future__ import annotations

import pytest

from core.modules.market_rules import MarketRules
from core.modules.strategy.core.engines.portfolio.fee_calculator import FeeCalculator


@pytest.fixture(autouse=True)
def _mount_a():
    MarketRules.mount("china_a_stock")
    yield
    MarketRules.reset()


def test_from_mounted_market_rules_china_a():
    fees = FeeCalculator.from_mounted_market_rules()
    assert fees.commission_rate == 0.00025
    assert fees.min_commission == 5.0
    assert fees.stamp_duty_rate == 0.0005
    # 卖出含印花税
    sell = fees.calculate_fees(100_000.0, "sell")
    buy = fees.calculate_fees(100_000.0, "buy")
    assert sell > buy
