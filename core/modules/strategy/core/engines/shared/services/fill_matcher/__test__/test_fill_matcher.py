"""DefaultFillMatcher：next_open / touch / defer。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.engines.shared.services.fill_matcher import (
    DefaultFillMatcher,
    quote_level_exit,
)
from core.modules.strategy.core.engines.shared.services.safe_values.safe_bar_value import (
    PriceLayer,
)


def test_quote_enter_next_open_and_touch() -> None:
    m = DefaultFillMatcher()
    bar = {"open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}
    assert (
        m.quote_enter(
            model="next_open",
            as_of="20250102",
            trigger_date="20250102",
            bar=bar,
            trigger_price=10.0,
            trigger_price_hfq=10.0,
        )
        is None
    )
    assert (
        m.quote_enter(
            model="next_open",
            as_of="20250103",
            trigger_date="20250102",
            bar=bar,
            trigger_price=10.0,
            trigger_price_hfq=10.0,
        )
        == 10.0
    )
    assert (
        m.quote_enter(
            model="touch",
            as_of="20250103",
            trigger_date="20250102",
            bar=bar,
            trigger_price=10.5,
            trigger_price_hfq=10.5,
        )
        == 10.5
    )
    assert (
        m.quote_enter(
            model="touch",
            as_of="20250103",
            trigger_date="20250102",
            bar=bar,
            trigger_price=12.0,
            trigger_price_hfq=12.0,
        )
        is None
    )


def test_quote_enter_intraday_stamp() -> None:
    m = DefaultFillMatcher()
    bar = {"open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}
    assert (
        m.quote_enter(
            model="next_open",
            as_of="202501021500",
            trigger_date="202501020930",
            bar=bar,
            trigger_price=10.0,
            trigger_price_hfq=10.0,
        )
        == 10.0
    )


def test_defer_exit_and_quote_exit() -> None:
    m = DefaultFillMatcher()
    assert m.defer_exit(exit_price_model="next_open", pending_kind=None) is True
    assert m.defer_exit(exit_price_model="next_open", pending_kind="fill_retry") is False
    assert m.defer_exit(exit_price_model="close", pending_kind=None) is False
    bar = {"open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}
    assert (
        m.quote_exit(
            model="open",
            as_of="20250102",
            bar=bar,
            defer_armed_as_of="20250102",
        )
        is None
    )
    assert (
        m.quote_exit(
            model="open",
            as_of="20250103",
            bar=bar,
            defer_armed_as_of="20250102",
        )
        == 10.0
    )


def test_level_map_uses_factor_for_raw_and_ignores_tiny_hfq_gap() -> None:
    bar = {
        "open": 10.0,
        "high": 10.0000001,
        "low": 9.0,
        "close": 10.0,
        "hfq": {"open": 20.0, "high": 20.0000001, "low": 18.0, "close": 20.0},
        "adj_factor": 2.0,
    }
    assert quote_level_exit(bar, 19.0, downward=True, layer=PriceLayer.RAW) == pytest.approx(9.5)
    assert quote_level_exit(bar, 19.0, downward=True) == pytest.approx(9.5)
