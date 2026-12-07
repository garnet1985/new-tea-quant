"""Live holdings must process_tick even when window-local ready is later."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from core.modules.strategy.core.engines.enumerator.slice_based.executor import (
    SliceTaskState,
)
from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)


def _settings() -> StrategySettings:
    return StrategySettings.from_dict(
        {
            "data": {
                "min_required_records": 5,
                "base": {"data_key": "stock.kline.daily", "params": {}, "indicators": {}},
                "required": [],
            },
            "simulation": {
                "execution": {"mode": "slice_based"},
                "price": {"entry_price": "next_open"},
            },
            "core": {},
        }
    )


def _bar(date: str, close: float = 10.0) -> dict:
    return {
        "date": date,
        "open": close,
        "high": close,
        "low": close,
        "close": close,
    }


def test_live_holding_advances_before_window_ready() -> None:
    settings = _settings()
    state = SliceTaskState(
        entity_ids=["600000.SH"],
        settings=settings,
        hook_runtime=MagicMock(),
        strategy_name="demo",
        entity_contracts={},
        global_data={},
        payload={"stock_info": {"600000.SH": {"id": "600000.SH"}}},
    )
    # Mark live without full register path.
    state.trackers["600000.SH"].pending_enter.append(SimpleNamespace())
    assert state.trackers["600000.SH"].has_live

    # Window-local ready far in the future; only one bar today.
    state._ready_date_by_entity = {"600000.SH": "20240210"}
    state._job_min_ready_date = "20240210"
    state._job_has_work = True
    state.entity_contracts = {
        "stock.kline.daily": MagicMock(
            # AsOfSlice.slice_contracts needs real contracts; stub via bind path.
        )
    }

    # Drive via _advance_live_holdings directly with sliced rows.
    sliced = {
        "600000.SH": {
            "stock.kline.daily": [_bar("20240201")],
        }
    }
    ticks: list[str] = []
    real_process = state.trackers["600000.SH"].process_tick

    def _spy(as_of, bar):
        ticks.append(as_of)
        # Avoid Investment.try_* on SimpleNamespace placeholder.
        if state.trackers["600000.SH"].pending_enter and not hasattr(
            state.trackers["600000.SH"].pending_enter[0], "try_enter"
        ):
            return
        return real_process(as_of, bar)

    state.trackers["600000.SH"].process_tick = _spy  # type: ignore[method-assign]
    hits = state._advance_live_holdings(as_of="20240201", sliced_by_entity=sliced)
    assert hits == 1
    assert ticks == ["20240201"]


def test_on_calendar_day_before_ready_still_ticks_live(monkeypatch) -> None:
    settings = _settings()
    state = SliceTaskState(
        entity_ids=["600000.SH"],
        settings=settings,
        hook_runtime=MagicMock(),
        strategy_name="demo",
        entity_contracts={},
        global_data={},
        payload={"stock_info": {"600000.SH": {"id": "600000.SH"}}},
    )
    state.trackers["600000.SH"].pending_enter.append(SimpleNamespace())
    state._ready_date_by_entity = {"600000.SH": "20240210"}
    state._job_min_ready_date = "20240210"
    state._job_has_work = True

    from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice

    monkeypatch.setattr(
        AsOfSlice,
        "slice_contracts",
        staticmethod(
            lambda *_a, **_k: {
                "600000.SH": {"stock.kline.daily": [_bar("20240201", 11.0)]}
            }
        ),
    )

    ticks: list[str] = []

    def _spy(as_of, bar):
        ticks.append(as_of)

    state.trackers["600000.SH"].process_tick = _spy  # type: ignore[method-assign]
    state.on_calendar_day("20240201", 0)
    assert ticks == ["20240201"]
