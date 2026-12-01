"""AsOfSlice.base_bar：日线 date / 亚日 bar_time。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice


def test_bar_time_key_prefers_bar_time() -> None:
    assert AsOfSlice.bar_time_key({"bar_time": "202501021500", "date": "20250102"}) == (
        "202501021500"
    )
    assert AsOfSlice.bar_time_key({"date": "20250102"}) == "20250102"
    assert AsOfSlice.bar_time_key({}) == ""


def test_base_bar_daily_date() -> None:
    slice_map = {
        "stock.kline.daily": [
            {"date": "20250101", "open": 1, "high": 2, "low": 0.5, "close": 1.5},
            {"date": "20250102", "open": 1.5, "high": 3, "low": 1, "close": 2},
        ]
    }
    bar = AsOfSlice.base_bar(
        slice_map,
        base_data_key="stock.kline.daily",
        as_of="20250102",
        min_required=2,
    )
    assert bar is not None
    assert bar["close"] == 2
    assert (
        AsOfSlice.base_bar(
            slice_map,
            base_data_key="stock.kline.daily",
            as_of="20250103",
            min_required=1,
        )
        is None
    )


def test_base_bar_intraday_bar_time() -> None:
    slice_map = {
        "stock.kline.8h": [
            {
                "bar_time": "202501020930",
                "open": 1,
                "high": 2,
                "low": 0.5,
                "close": 1.2,
            },
            {
                "bar_time": "202501021500",
                "open": 1.2,
                "high": 2.5,
                "low": 1,
                "close": 2.0,
            },
        ]
    }
    bar = AsOfSlice.base_bar(
        slice_map,
        base_data_key="stock.kline.8h",
        as_of="202501021500",
        min_required=2,
    )
    assert bar is not None
    assert bar["close"] == 2.0
    assert (
        AsOfSlice.base_bar(
            slice_map,
            base_data_key="stock.kline.8h",
            as_of="202501020930",
            min_required=1,
        )
        is None
    )


def test_base_bar_min_required() -> None:
    slice_map = {
        "stock.kline.8h": [
            {
                "bar_time": "202501021500",
                "open": 1,
                "high": 2,
                "low": 0.5,
                "close": 1.5,
            }
        ]
    }
    assert (
        AsOfSlice.base_bar(
            slice_map,
            base_data_key="stock.kline.8h",
            as_of="202501021500",
            min_required=2,
        )
        is None
    )
