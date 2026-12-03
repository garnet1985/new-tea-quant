"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

LIST_STATUS_LISTED = "L"
LIST_STATUS_DELISTED = "D"
LIST_STATUS_SUSPENDED = "P"

FILTER_DIMENSIONS = frozenset({"area", "industry", "board", "market", "list_status"})

PIT_DELIST_EMPTY_SQL = (
    "delist_date IS NULL OR delist_date = '' "
    "OR delist_date IN ('0', '0.0')"
)

__all__ = [
    "FILTER_DIMENSIONS",
    "LIST_STATUS_DELISTED",
    "LIST_STATUS_LISTED",
    "LIST_STATUS_SUSPENDED",
    "PIT_DELIST_EMPTY_SQL",
]