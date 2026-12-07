"""DataSettings.derive_history_need / W_need runtime derivation."""
from __future__ import annotations

from core.modules.strategy.core.engines.shared.services.strategy_settings.data_settings import (
    DataSettings,
)


def test_derive_history_need_maxes_declared_lookbacks() -> None:
    raw = {
        "data": {
            "min_required_records": 20,
            "history_lookback": 40,
            "base": {
                "data_key": "stock.kline.daily",
                "indicators": {"ma": [{"length": 60}], "rsi": [{"length": 14}]},
            },
            "required": [
                {
                    "data_key": "stock.kline.weekly",
                    "indicators": {"ema": [{"length": 30}]},
                }
            ],
        },
        "core": {"lookback_days": 25, "top_n": 10},
    }
    assert DataSettings.derive_history_need(raw) == 60


def test_derive_history_need_empty_is_zero() -> None:
    assert DataSettings.derive_history_need({}) == 0
    assert DataSettings.derive_history_need({"data": {}, "core": {}}) == 0


def test_history_need_records_on_instance_does_not_mutate() -> None:
    raw = {
        "data": {
            "min_required_records": 10,
            "base": {
                "data_key": "stock.kline.daily",
                "indicators": {"sma": [{"length": 50}]},
            },
        },
        "core": {},
    }
    ds = DataSettings(raw_settings=raw)
    assert ds.history_need_records() == 50
    assert ds.min_required_records == 10
    assert raw["data"]["min_required_records"] == 10
    assert "history_lookback" not in raw["data"]
