"""halt contract：与窗相交的时段留下。"""

from core.modules.data_contract.core.data_contracts.stock_halt_periods.contract import (
    StockHaltPeriodsContract,
)


def test_clip_carries_open_period_started_before_window():
    rows = [
        {
            "stock_id": "600000.SH",
            "start_date": "20240430",
            "end_date": None,
        },
        {
            "stock_id": "600000.SH",
            "start_date": "20200101",
            "end_date": "20241231",
        },
    ]
    out = StockHaltPeriodsContract._clip_to_window(
        rows, {"start": "20250101", "end": "20260101"}
    )
    assert len(out) == 1
    assert out[0]["start_date"] == "20250101"
    assert out[0]["end_date"] is None


def test_clip_without_window_is_passthrough():
    rows = [{"start_date": "20240430", "end_date": None}]
    assert StockHaltPeriodsContract._clip_to_window(rows, {}) == rows
