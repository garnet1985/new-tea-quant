"""Tests for validate_row_dicts (loose schema)."""

from __future__ import annotations

import pytest

from core.infra.db.contracts import RowValidationError, validate_row_dicts

FIELDS = [
    {
        "name": "date",
        "type": "varchar",
        "length": 8,
        "isRequired": True,
        "nullable": False,
    },
    {
        "name": "close",
        "type": "float",
        "isRequired": True,
        "nullable": True,
    },
    {
        "name": "note",
        "type": "varchar",
        "isRequired": False,
        "nullable": True,
    },
]


def test_ok_with_extra_fields() -> None:
    validate_row_dicts(
        FIELDS,
        [{"date": "20200101", "close": 1.5, "extra": "ok"}],
        unique_keys=["date"],
    )


def test_missing_required() -> None:
    with pytest.raises(RowValidationError, match="缺少必填字段: date"):
        validate_row_dicts(FIELDS, [{"close": 1.0}], unique_keys=["date"])


def test_null_non_nullable() -> None:
    with pytest.raises(RowValidationError, match="不可为 null"):
        validate_row_dicts(FIELDS, [{"date": None, "close": 1.0}], unique_keys=["date"])


def test_type_mismatch() -> None:
    with pytest.raises(RowValidationError, match="类型不符合 FLOAT"):
        validate_row_dicts(
            FIELDS, [{"date": "20200101", "close": "x"}], unique_keys=["date"]
        )


def test_unique_conflict() -> None:
    rows = [
        {"date": "20200101", "close": 1.0},
        {"date": "20200101", "close": 2.0},
    ]
    with pytest.raises(RowValidationError, match="unique_keys 冲突"):
        validate_row_dicts(FIELDS, rows, unique_keys=["date"])


def test_no_fields_still_checks_unique_keys() -> None:
    with pytest.raises(RowValidationError, match="缺少 unique_keys"):
        validate_row_dicts(None, [{"close": 1}], unique_keys=["date"])


def test_shell_not_list() -> None:
    with pytest.raises(RowValidationError, match="须为 list"):
        validate_row_dicts(FIELDS, {"date": "20200101"})  # type: ignore[arg-type]
