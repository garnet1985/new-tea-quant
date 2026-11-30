"""Tests for decision BFF implementer wiring."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from core.bff.APIs.strategy.routes.decision.implementer import (
    StrategyDecisionImplementer,
)


def _engine(**kwargs):
    opp = SimpleNamespace(
        local_id=1,
        entity_id="000001.SZ",
        name="平安银行",
        entry_price_raw=10.0,
        ticker_stats=None,
    )
    defaults = dict(
        dm_id="1",
        version_id="3",
        strategy_key="rsi_v1",
        status="in_progress",
        phase="picking",
        is_completed=False,
        current_date="20250407",
        draft={},
        account=SimpleNamespace(
            cash=1_000_000.0,
            initial_cash=1_000_000.0,
            open_position_count=lambda: 0,
        ),
        allocation=SimpleNamespace(max_portfolio_size=10),
        timeline=SimpleNamespace(asof_stats=lambda _d: None),
        opportunities=lambda: [opp],
        opportunity_by_local=lambda lid: opp if lid == 1 else None,
        holdings=lambda: [],
        info=lambda tokens: {
            "entity_id": "000001.SZ",
            "name": "平安银行",
            "as_of": "20250407",
            "stats": {},
            "ticker_stats": {},
            "columns": ["date"],
            "rows": [],
        },
        set_pick=MagicMock(),
        done=MagicMock(),
        reset=MagicMock(),
        next=MagicMock(
            return_value=SimpleNamespace(
                logs=[
                    SimpleNamespace(
                        date="20250408",
                        entity_id="000001.SZ",
                        name="平安银行",
                        shares=100,
                        profit=10.0,
                        goal_names="win10%",
                        reason="take_profit",
                    )
                ]
            )
        ),
    )
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_open")
def test_open_session_returns_snapshot(mock_open, _resolve):
    mock_open.return_value = _engine()
    impl = StrategyDecisionImplementer().lazy_load()
    msg = impl.open_session("rsi_v1", new_session=True)
    mock_open.assert_called_once_with(
        "rsi_v1", version_id=None, session_id=None, new_session=True
    )
    assert msg["dm_id"] == "1"
    assert msg["phase"] == "picking"


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_list")
def test_list_sessions(mock_list, _resolve):
    mock_list.return_value = {
        "version_id": "3",
        "strategy_key": "rsi_v1",
        "has_portfolio": False,
        "sessions": [],
    }
    impl = StrategyDecisionImplementer().lazy_load()
    msg = impl.list_sessions("rsi_v1", version_id="3")
    mock_list.assert_called_once_with("rsi_v1", version_id="3")
    assert msg["version_id"] == "3"
    assert msg["sessions"] == []
    assert msg["last_session_id"] == ""
    assert msg["has_completed"] is False


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_open")
def test_next_includes_exits(mock_open, _resolve):
    mock_open.return_value = _engine()
    impl = StrategyDecisionImplementer().lazy_load()
    msg = impl.next("rsi_v1", "1")
    assert msg["exits"][0]["goal_names"] == "win10%"
    mock_open.return_value.next.assert_called_once_with()


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_delete")
def test_delete_session(mock_delete, _resolve):
    mock_delete.return_value = {"ok": True, "dm_id": "1", "version_id": "3"}
    impl = StrategyDecisionImplementer().lazy_load()
    out = impl.delete_session("rsi_v1", "1", version_id="3")
    mock_delete.assert_called_once_with("rsi_v1", "1", version_id="3")
    assert out["ok"] is True


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
def test_get_session_requires_id(_resolve):
    impl = StrategyDecisionImplementer().lazy_load()
    with pytest.raises(ValueError, match="session"):
        impl.get_session("rsi_v1", "  ")


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_open")
def test_info_builds_tokens(mock_open, _resolve):
    engine = _engine()
    engine.open_lots = {}
    engine.info = MagicMock(
        return_value={
            "entity_id": "000001.SZ",
            "name": "平安银行",
            "as_of": "20250407",
            "stats": {},
            "ticker_stats": {},
            "columns": ["date"],
            "rows": [],
        }
    )
    mock_open.return_value = engine
    impl = StrategyDecisionImplementer().lazy_load()
    out = impl.info("rsi_v1", "1", target="1", n=120, columns=["close", "rsi"])
    engine.info.assert_called_once_with(["1", "120", "close,rsi"])
    assert out.get("planned_levels") == []


def test_planned_levels_for_info_uses_buy_day_close():
    from types import SimpleNamespace

    from core.bff.APIs.strategy.routes.decision.implementer import (
        StrategyDecisionImplementer,
    )

    class _Goal:
        take_profit_stages = (
            SimpleNamespace(ratio=0.2, custom=None, name="win20%"),
        )
        stop_loss_stages = (
            SimpleNamespace(ratio=-0.2, custom=None, name="loss20%"),
        )

        def exit_price(self, stage, basis):
            return float(basis) * (1.0 + float(stage.ratio))

    engine = SimpleNamespace(
        open_lots={
            "a": SimpleNamespace(
                entity_id="002531.SZ",
                buy_date="20230404",
                buy_price=14.69,
            )
        },
        settings=SimpleNamespace(goal=_Goal()),
    )
    levels = StrategyDecisionImplementer._planned_levels_for_info(
        engine,
        entity_id="002531.SZ",
        candles=[{"date": "20230404", "close": 5.0}],
    )
    assert levels == [
        {"kind": "take_profit", "ratio": 0.2, "price": 6.0, "label": "win20%"},
        {"kind": "stop_loss", "ratio": -0.2, "price": 4.0, "label": "loss20%"},
    ]


def test_planned_levels_skips_print_price_fallback():
    from types import SimpleNamespace

    from core.bff.APIs.strategy.routes.decision.implementer import (
        StrategyDecisionImplementer,
    )

    class _Goal:
        take_profit_stages = (
            SimpleNamespace(ratio=0.2, custom=None, name="win20%"),
        )
        stop_loss_stages = ()

        def exit_price(self, stage, basis):
            return float(basis) * (1.0 + float(stage.ratio))

    engine = SimpleNamespace(
        open_lots={
            "a": SimpleNamespace(
                entity_id="002890.SZ",
                buy_date="20230101",
                buy_price=14.69,
            )
        },
        settings=SimpleNamespace(goal=_Goal()),
    )
    # 买入日不在窗口且无 _bar_on：不得用打印价，否则前复权主图上看不见
    levels = StrategyDecisionImplementer._planned_levels_for_info(
        engine,
        entity_id="002890.SZ",
        candles=[{"date": "20230601", "close": 8.0}],
    )
    assert levels == []


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_open")
def test_get_report_requires_completed(mock_open, _resolve):
    mock_open.return_value = _engine(is_completed=False)
    impl = StrategyDecisionImplementer().lazy_load()
    with pytest.raises(ValueError, match="尚未走完"):
        impl.get_report("rsi_v1", "1")


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_open")
def test_get_report_loads_overall(mock_open, _resolve, tmp_path):
    session_dir = tmp_path / "1"
    session_dir.mkdir()
    (session_dir / "overall_report.json").write_text("{}", encoding="utf-8")
    engine = _engine(is_completed=True)
    engine.store = SimpleNamespace(session_dir=lambda _dm_id: session_dir)
    engine.finalize = MagicMock()
    mock_open.return_value = engine
    impl = StrategyDecisionImplementer().lazy_load()
    with patch(
        "core.modules.strategy.Strategy.load_overall_report_ui",
        return_value={"capitalMetrics": {"roi": 0.12}},
    ), patch(
        "core.bff.APIs.strategy.helpers.portfolio_event_timeline.attach_portfolio_event_timeline",
        side_effect=lambda slot, _dirs: slot,
    ):
        msg = impl.get_report("rsi_v1", "1")
    engine.finalize.assert_not_called()
    assert msg["dm_id"] == "1"
    assert msg["report"]["capitalMetrics"]["roi"] == 0.12


@patch(
    "core.bff.APIs.strategy.routes.decision.implementer.Strategy.resolve",
    return_value="rsi_v1",
)
@patch("core.bff.APIs.strategy.routes.decision.implementer.Strategy.decision_open")
def test_set_pick_forwards_note(mock_open, _resolve):
    engine = _engine()
    mock_open.return_value = engine
    impl = StrategyDecisionImplementer().lazy_load()
    impl.set_pick("rsi_v1", "1", local_id=1, shares=100, note="试仓")
    engine.set_pick.assert_called_once_with(1, 100, note="试仓")


def test_query_stock_status_batches_via_contracts():
    impl = StrategyDecisionImplementer().lazy_load()
    with pytest.raises(ValueError, match="date"):
        impl.query_stock_status(stock_ids=["600000.SH"], date="")

    st_contract = MagicMock()
    st_contract.is_loaded = True
    st_contract.get_data.return_value = {
        "600000.SH": [
            {
                "stock_id": "600000.SH",
                "st_level": "ST",
                "start_date": "20240101",
                "end_date": "20241231",
            }
        ]
    }
    list_contract = MagicMock()
    list_contract.is_loaded = True
    list_contract.get_data.return_value = [
        {"id": "600000.SH", "delist_date": "20240110"},
    ]

    def _issue(key, **_kwargs):
        if key == "stock.st_periods":
            return st_contract
        if key == "stock.list":
            return list_contract
        raise AssertionError(f"unexpected key {key}")

    with patch(
        "core.modules.data_contract.ContractIssuer.issue",
        side_effect=_issue,
    ):
        msg = impl.query_stock_status(
            stock_ids=["600000.SH", ""],
            date="2024-01-15",
        )
    assert msg["date"] == "20240115"
    assert msg["statuses"] == {"600000.SH": ["st", "delisted"]}
