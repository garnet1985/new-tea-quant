"""全局时序不得在历史时点露出未来行。"""
from __future__ import annotations

import pytest

from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
from core.modules.strategy.core.hooks.hook_params import Records
from core.modules.strategy.core.services.entity_loader.global_pit import (
    PIT_KEY,
    GlobalPitCursor,
    filter_rows,
    pack_shm,
    unpack_shm,
)

pytestmark = pytest.mark.force_run

LPR = [
    {"date": "20200120", "lpr_1_y": 4.15},
    {"date": "20201231", "lpr_1_y": 3.85},
    {"date": "20251222", "lpr_1_y": 3.00},
]


def test_unsorted_series_keeps_the_earlier_row() -> None:
    loaded = {
        "macro.lpr": [
            {"date": "20251222", "lpr_1_y": 3.0},
            {"date": "20200120", "lpr_1_y": 4.15},
        ],
        PIT_KEY: {"macro.lpr": "date"},
    }
    visible = GlobalPitCursor(loaded).visible("20200601")
    assert [row["date"] for row in visible["macro.lpr"]] == ["20200120"]


def test_future_sentinel_is_invisible_on_a_past_day() -> None:
    loaded = {
        "macro.lpr": LPR,
        "stock.list": [{"id": "000001.SZ", "list_status": "L"}],
        PIT_KEY: {"macro.lpr": "date"},
    }
    visible = GlobalPitCursor(loaded).visible("20200102")
    assert PIT_KEY not in visible
    assert visible["macro.lpr"] == []
    assert visible["stock.list"] == [{"id": "000001.SZ", "list_status": "L"}]

    later = GlobalPitCursor(loaded).visible("20200601")
    assert [row["date"] for row in later["macro.lpr"]] == ["20200120"]
    records = Records(items=later, base_data_key="stock.kline.daily")
    assert records.field("lpr_1_y", "macro.lpr") == 4.15


def test_window_clip_drops_rows_outside_the_backtest() -> None:
    kept = filter_rows(
        LPR,
        time_field="date",
        start="20200101",
        end="20201231",
    )
    assert [row["date"] for row in kept] == ["20200120", "20201231"]


def test_static_table_is_not_sliced() -> None:
    rows = [{"id": "a"}, {"id": "b"}]
    assert GlobalPitCursor({"stock.list": rows}).visible("20200102")["stock.list"] == rows


def test_shm_envelope_keeps_time_fields() -> None:
    packed = pack_shm(
        {"macro.lpr": LPR, "stock.list": [{"id": "1"}]},
        {"macro.lpr": "date"},
    )
    loaded = unpack_shm(packed)
    assert loaded[PIT_KEY] == {"macro.lpr": "date"}
    merged = AsOfSlice.with_global(
        loaded,
        {"stock.kline.daily": [{"date": "20200102", "close": 1}]},
        "20200102",
    )
    assert PIT_KEY not in merged
    assert merged["macro.lpr"] == []
    assert merged["stock.kline.daily"][0]["close"] == 1


def test_cursor_advances_once_and_reuses_the_same_day() -> None:
    loaded = {"macro.lpr": LPR, PIT_KEY: {"macro.lpr": "date"}}
    cursor = GlobalPitCursor(loaded)
    first = cursor.visible("20200601")
    again = cursor.visible("20200601")
    assert again["macro.lpr"] is first["macro.lpr"]
    assert [row["date"] for row in first["macro.lpr"]] == ["20200120"]
    later = cursor.visible("20210101")
    assert [row["date"] for row in later["macro.lpr"]] == ["20200120", "20201231"]
    assert "20251222" not in [row["date"] for row in later["macro.lpr"]]
    merged_a = cursor.merge({"k": 1}, "20210101")
    merged_b = cursor.merge({"k": 2}, "20210101")
    assert merged_a["macro.lpr"] is merged_b["macro.lpr"]


def test_pack_without_time_fields_stays_a_plain_dict() -> None:
    assert pack_shm({"k": [1]}, {}) == {"k": [1]}
    assert unpack_shm({"k": [1]}) == {"k": [1]}
