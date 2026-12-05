"""Loose row-dict validation against table-style field dicts (shared by tables / contracts)."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence, Tuple


_TEXT_TYPES = frozenset({"VARCHAR", "CHAR", "TEXT", "UUID", "ENUM"})
_INT_TYPES = frozenset({"INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT"})
_FLOAT_TYPES = frozenset({"FLOAT", "REAL", "DOUBLE", "DECIMAL", "NUMERIC"})
_BOOL_TYPES = frozenset({"BOOLEAN"})
_JSON_TYPES = frozenset({"JSON", "JSONB"})
# DATE/DATETIME/TIMESTAMP in NTQ payloads are often YYYYMMDD strings; accept str or datetime-like.
_TEMPORAL_TYPES = frozenset({"DATE", "DATETIME", "TIMESTAMP", "TIME"})


class RowValidationError(ValueError):
    """Raised when row dicts fail loose schema / unique_keys checks."""


def _field_type(field: Mapping[str, Any]) -> str:
    return str(field.get("type") or "").strip().upper()


def _is_required(field: Mapping[str, Any]) -> bool:
    if "isRequired" in field:
        return bool(field.get("isRequired"))
    return not bool(field.get("nullable", field.get("isNullable", True)))


def _is_nullable(field: Mapping[str, Any]) -> bool:
    return bool(field.get("nullable", field.get("isNullable", True)))


def _type_ok(field_type: str, value: Any) -> bool:
    if field_type in _TEXT_TYPES:
        return isinstance(value, str)
    if field_type in _INT_TYPES:
        return isinstance(value, int) and not isinstance(value, bool)
    if field_type in _FLOAT_TYPES:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if field_type in _BOOL_TYPES:
        return isinstance(value, bool)
    if field_type in _JSON_TYPES:
        return isinstance(value, (dict, list))
    if field_type in _TEMPORAL_TYPES:
        return isinstance(value, str) or hasattr(value, "isoformat")
    if field_type == "BLOB":
        return isinstance(value, (bytes, bytearray, memoryview))
    # Unknown types: presence-only (loose).
    return True


def _unique_tuple(row: Mapping[str, Any], unique_keys: Sequence[str]) -> Tuple[Any, ...]:
    return tuple(row.get(k) for k in unique_keys)


def validate_row_dicts(
    fields: Optional[Sequence[Mapping[str, Any]]],
    rows: Sequence[Any],
    *,
    unique_keys: Optional[Sequence[str]] = None,
    check_unique: bool = True,
) -> None:
    """Validate a list of row dicts with a loose field schema.

    - Only listed fields are checked; extra keys on rows are ignored.
    - Required fields must be present (key in row).
    - ``None`` values allowed only when the field is nullable.
    - Coarse type checks use the same ``type`` strings as table ``schema.py`` fields.
    - ``unique_keys`` (if given) must be present on each row; duplicates fail when
      ``check_unique`` is True.

    Raises:
        RowValidationError: on the first violation.
    """
    if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)):
        raise RowValidationError(f"rows 须为 list/序列，当前类型: {type(rows).__name__}")

    field_list = list(fields or [])
    ukeys = [str(k).strip() for k in (unique_keys or []) if str(k).strip()]

    seen: set[Tuple[Any, ...]] = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise RowValidationError(f"rows[{idx}] 须为 dict，当前类型: {type(row).__name__}")

        for field in field_list:
            name = str(field.get("name") or "").strip()
            if not name:
                raise RowValidationError("fields 条目缺少 name")
            required = _is_required(field)
            if name not in row:
                if required:
                    raise RowValidationError(f"rows[{idx}] 缺少必填字段: {name}")
                continue
            value = row[name]
            if value is None:
                if not _is_nullable(field):
                    raise RowValidationError(f"rows[{idx}].{name} 不可为 null")
                continue
            ftype = _field_type(field)
            if ftype and not _type_ok(ftype, value):
                raise RowValidationError(
                    f"rows[{idx}].{name} 类型不符合 {ftype}: {type(value).__name__}"
                )

        if ukeys:
            for k in ukeys:
                if k not in row:
                    raise RowValidationError(f"rows[{idx}] 缺少 unique_keys 字段: {k}")
            if check_unique:
                key = _unique_tuple(row, ukeys)
                if key in seen:
                    raise RowValidationError(
                        f"rows[{idx}] unique_keys 冲突: {dict(zip(ukeys, key, strict=False))}"
                    )
                seen.add(key)


__all__ = ["RowValidationError", "validate_row_dicts"]
