"""日线回归 + 1h 演示契约 smoke：轴 / 切窗 / AsOf / FillMatcher 串起来。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.backtest_engine.contracts import Timeline
from core.modules.backtest_engine.core.schedule.slice_based.orchestrator import (
    SliceOrchestrator,
)
from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.market_rules import MarketRules
from core.modules.market_rules.core.session_bars import expand_session_bar_times
from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
from core.modules.strategy.core.engines.shared.services.fill_matcher import (
    DefaultFillMatcher,
)
from core.modules.strategy.core.helpers.kline_contract import kline_data_key
from core.modules.strategy.core.helpers.trade_date import trade_date_of


@pytest.fixture(autouse=True)
def _reset_mr():
    MarketRules.reset()
    yield
    MarketRules.reset()


def test_daily_regression_window_asof_fill() -> None:
    days = ["20250102", "20250103", "20250106", "20250107"]
    tl = Timeline.from_points(days, start=days[0], end=days[-1], kind="calendar")
    assert tl.kind == "calendar"
    windows = SliceOrchestrator.split_windows(list(tl.points), 2)
    assert windows == [(0, 1), (2, 3)]

    slice_map = {
        DATA_KEY.STOCK_KLINE_DAILY: [
            {"date": "20250102", "open": 1, "high": 2, "low": 0.5, "close": 1.5},
            {"date": "20250103", "open": 1.5, "high": 3, "low": 1, "close": 2.0},
        ]
    }
    bar = AsOfSlice.base_bar(
        slice_map,
        base_data_key=DATA_KEY.STOCK_KLINE_DAILY,
        as_of="20250103",
        min_required=2,
    )
    assert bar is not None and bar["close"] == 2.0

    m = DefaultFillMatcher()
    assert (
        m.quote_enter(
            model="next_open",
            as_of="20250103",
            trigger_date="20250102",
            bar=bar,
            trigger_price=1.5,
            trigger_price_hfq=1.5,
        )
        == 1.5
    )
    assert kline_data_key("daily") == DATA_KEY.STOCK_KLINE_DAILY


def test_one_hour_demo_axis_slice_asof_contract() -> None:
    MarketRules.mount("china_a_stock")
    open_days = ["20250102", "20250103", "20250106"]
    sess = MarketRules.current().session()
    hourly = expand_session_bar_times(open_days, sess, "1h")
    assert len(hourly) > 6
    assert all(len(p) == 12 for p in hourly)

    # 切窗按开市日：用 session 粗粒度 2 根/日轴验证 planner（不绑死 1h 根数）
    dual = expand_session_bar_times(open_days, sess, "8h")
    assert len(dual) == 6
    tl = Timeline.from_points(
        dual,
        start=open_days[0],
        end=open_days[-1],
        kind="clock",
        meta={"bar_interval": "1h", "open_date_count": len(open_days)},
    )
    assert tl.kind == "clock"
    assert trade_date_of(tl.points[0]) == "20250102"
    windows = SliceOrchestrator.split_windows(list(tl.points), 2)
    assert windows == [(0, 3), (4, 5)]

    key = DATA_KEY.STOCK_KLINE_1H
    assert kline_data_key("1h") == key
    with pytest.raises(ValueError, match="未知内置 K 线 term"):
        kline_data_key("5m")
    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}
    issued = ContractIssuer.issue(key, entity_ids=["600000.SH"], fill_in_data=False)
    assert issued.get_base_time_field() == "bar_time"
    assert issued.normalize_as_of("202501021500") == "202501021500"

    rows = [
        {
            "bar_time": "202501020930",
            "open": 10,
            "high": 11,
            "low": 9,
            "close": 10.5,
        },
        {
            "bar_time": "202501021500",
            "open": 10.5,
            "high": 12,
            "low": 10,
            "close": 11.0,
        },
    ]
    bar = AsOfSlice.base_bar(
        {key: rows},
        base_data_key=key,
        as_of="202501021500",
        min_required=2,
    )
    assert bar is not None and bar["close"] == 11.0

    m = DefaultFillMatcher()
    px = m.quote_enter(
        model="next_open",
        as_of="202501021500",
        trigger_date="202501020930",
        bar=bar,
        trigger_price=10.5,
        trigger_price_hfq=10.5,
    )
    assert px == 10.5
