"""resolve_run_timeline：1d / 形态合法的 Nm|Nh。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.market_rules import MarketRules
from core.modules.strategy.core.helpers.run_timeline import (
    is_known_bar_interval,
    normalize_bar_interval,
    resolve_run_timeline,
)


@pytest.fixture(autouse=True)
def _reset_mr():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_normalize_bar_interval() -> None:
    assert normalize_bar_interval("daily") == "1d"
    assert normalize_bar_interval("1h") == "1h"
    assert is_known_bar_interval("1h")
    assert is_known_bar_interval("8h")
    assert is_known_bar_interval("1m")
    assert is_known_bar_interval("5m")
    assert not is_known_bar_interval("hourly")
    assert not is_known_bar_interval("0h")


def test_resolve_1d_and_1h(monkeypatch: pytest.MonkeyPatch) -> None:
    MarketRules.mount("china_a_stock")

    class _Cal:
        def load_open_dates(self, start, end, *, market=""):
            return ["20250102", "20250103"]

    class _Svc:
        calendar = _Cal()

    class _DM:
        def __init__(self, *a, **k):
            self.service = _Svc()

    monkeypatch.setattr("core.modules.data_manager.DataManager", _DM)
    from core.modules.backtest_engine.contracts import Timeline

    monkeypatch.setattr(
        Timeline,
        "validate_window",
        classmethod(lambda cls, s, e: (s, e)),
    )

    d = resolve_run_timeline("20250102", "20250103", bar_interval="1d")
    assert d.kind == "calendar"
    assert list(d.points) == ["20250102", "20250103"]

    c = resolve_run_timeline("20250102", "20250103", bar_interval="1h")
    assert c.kind == "clock"
    assert c.meta.get("bar_interval") == "1h"
    assert len(c.points) > 4
    assert all(len(p) == 12 for p in c.points)
    assert c.points[0].startswith("20250102")
