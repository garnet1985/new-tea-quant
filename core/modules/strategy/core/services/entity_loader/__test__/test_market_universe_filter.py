"""按 market_id / universe_id_pattern 过滤宇宙。"""

from __future__ import annotations

import pytest

from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)
from core.modules.strategy.core.services.entity_loader.market_universe_filter import (
    filter_entity_ids_for_market,
    market_id_from_settings,
)
from core.modules.strategy.core.services.entity_loader.sample_list_resolver import (
    SampleListResolver,
)

pytestmark = pytest.mark.force_run

_MIXED = [
    "000001.SZ",
    "600000.SH",
    "0700.HK",
    "AAPL.US",
    "920665.BJ",
]


def test_filter_china_a_keeps_sh_sz_bj() -> None:
    out = filter_entity_ids_for_market(_MIXED, market_id="china_a_stock")
    assert out == ["000001.SZ", "600000.SH", "920665.BJ"]


def test_filter_hong_kong_keeps_hk_suffix() -> None:
    out = filter_entity_ids_for_market(_MIXED, market_id="hong_kong")
    assert out == ["0700.HK"]


def test_filter_us_keeps_us_suffix() -> None:
    out = filter_entity_ids_for_market(_MIXED, market_id="us_stock")
    assert out == ["AAPL.US"]


def test_sample_list_resolver_applies_market_before_sampling() -> None:
    from types import SimpleNamespace

    settings = StrategySettings.to_usable({"market_id": "hong_kong"})
    info = SimpleNamespace(
        key="lab/hk",
        unique_relative_path="lab/hk",
        hooks_module_path="",
        hooks_class=None,
        strategy_file="",
    )
    out = SampleListResolver.resolve(info, settings, universe=_MIXED)
    assert out == ["0700.HK"]


def test_market_id_from_settings() -> None:
    s = StrategySettings.to_usable({"market_id": "us_stock"})
    assert market_id_from_settings(s) == "us_stock"
    assert market_id_from_settings({"market_id": "hong_kong"}) == "hong_kong"
    assert market_id_from_settings(None) == ""
