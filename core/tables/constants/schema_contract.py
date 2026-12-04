"""表 schema.py 契约键（test_api / 文档对齐）。"""

from __future__ import annotations

REQUIRED_SCHEMA_KEYS = frozenset(
    {"name", "fields", "primaryKey", "storage_domain", "update_key", "kind"}
)

__all__ = ["REQUIRED_SCHEMA_KEYS"]