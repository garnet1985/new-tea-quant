"""sampling.strata：A 股内置分层；其他市场空。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.market_rules import MarketRules


@pytest.fixture(autouse=True)
def _reset():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_china_a_has_strata_and_classifies() -> None:
    rules = MarketRules.mount("china_a_stock")
    ids = {s["id"] for s in rules.sampling_strata()}
    assert "ke_chuang_ban" in ids
    assert "chuang_ye_ban" in ids
    assert "shanghai_main" in ids
    assert rules.classify_sampling_stratum("688001.SH") == "ke_chuang_ban"
    assert rules.classify_sampling_stratum("300750.SZ") == "chuang_ye_ban"
    assert rules.classify_sampling_stratum("600000.SH") == "shanghai_main"
    assert rules.classify_sampling_stratum("000001.SZ") == "shenzhen_main"
    assert rules.classify_sampling_stratum("AAPL.US") == "other"


def test_us_stock_has_empty_strata() -> None:
    rules = MarketRules.mount("us_stock")
    assert rules.sampling_strata() == []
    assert rules.classify_sampling_stratum("AAPL.US") == "other"
