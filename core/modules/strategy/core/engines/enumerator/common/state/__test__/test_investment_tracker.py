"""InvestmentTracker：未完结时不叠第二笔。"""

from types import SimpleNamespace

from core.modules.strategy.core.engines.enumerator.common.state.investment_tracker import (
    InvestmentTracker,
)
from core.modules.strategy.core.engines.shared.data_class import Lifecycle


def test_register_from_opportunity_skips_when_live():
    tracker = InvestmentTracker(entity_id="000584.SZ")
    tracker.pending_enter.append(object())
    assert tracker.has_live
    assert (
        tracker.register_from_opportunity(
            None,
            settings=None,
            open_dates=(),
            strategy_name="",
            stock_info={},
            trigger_date="20250701",
            trigger_price=0.24,
        )
        is None
    )
    assert tracker._investment_index == 0


def test_finish_sample_keeps_open_positions():
    tracker = InvestmentTracker(entity_id="600000.SH")
    held = SimpleNamespace(lifecycle=Lifecycle.OPEN)
    tracker.open.append(held)
    tracker.finish_sample({"date": "20240110", "close": 12})
    assert tracker.open == [held]
    assert tracker.completed == []
