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
    # 2023-08-28 前印花税 0.1%，当日及之后 0.05%（佣金同为 25）
    assert fees.calculate_fees(100_000.0, "sell", as_of_date="20230827") == 125.0
    assert fees.calculate_fees(100_000.0, "sell", as_of_date="20230828") == 75.0


def test_hong_kong_stamp_duty_follows_effective_date():
    MarketRules.mount("hong_kong")
    fees = FeeCalculator.from_mounted_market_rules()
    # 未传日期用现行每边 0.13%；引擎仍只在卖出侧计入印花税
    assert fees.stamp_duty_rate == 0.0013
    assert fees.rates_on("20210731")[2] == 0.001
    assert fees.rates_on("20210801")[2] == 0.0013
