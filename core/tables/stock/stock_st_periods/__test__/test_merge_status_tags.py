"""merge_status_tags_by_ids — ST 区间 + 退市日合并。"""

from __future__ import annotations

import pytest

from core.tables.stock.stock_st_periods.st_period_rules import merge_status_tags_by_ids

pytestmark = pytest.mark.force_run


def test_merge_status_merges_st_and_delisted() -> None:
    out = merge_status_tags_by_ids(
        ["600000.SH", "002505.SZ", "600000.SH"],
        "2024-09-01",
        periods_by_id={
            "600000.SH": [
                {
                    "stock_id": "600000.SH",
                    "st_level": "ST",
                    "start_date": "20240101",
                    "end_date": "20241231",
                }
            ],
            "002505.SZ": [],
        },
        delist_date_by_id={
            "600000.SH": None,
            "002505.SZ": "20240830",
        },
    )
    assert out["600000.SH"] == ["st"]
    assert out["002505.SZ"] == ["delisted"]
    assert list(out.keys()) == ["600000.SH", "002505.SZ"]


def test_merge_status_star_st_and_empty_date() -> None:
    assert merge_status_tags_by_ids(
        ["300108.SZ"],
        "20240201",
        periods_by_id={
            "300108.SZ": [
                {
                    "stock_id": "300108.SZ",
                    "st_level": "STAR_ST",
                    "start_date": "20240101",
                    "end_date": None,
                }
            ]
        },
        delist_date_by_id={"300108.SZ": ""},
    ) == {"300108.SZ": ["star_st"]}
    assert merge_status_tags_by_ids(
        ["300108.SZ"],
        "",
        periods_by_id={"300108.SZ": []},
        delist_date_by_id={},
    ) == {"300108.SZ": []}
