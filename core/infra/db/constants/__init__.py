"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

CONFIG_OVERLAY_ENV = "NTQ_DATABASE_CONFIG_JSON"
PRE_MIRROR_FILENAME = "pre_mirror_core_table_schemas.json"

MYSQL_INSERT_BATCH_ROW_CAP = 1000
PG_INSERT_BATCH_ROW_CAP = 10_000
SQL_PLACEHOLDER_MAX = 65_535

SYSTEM_CMD_MARKERS = (
    "fileprovider",
    "mds_stores",
    "spotlight",
    "corespotlightd",
    "cloudd",
)

ACTIVE_APP_MARKERS = (
    "launcher.py",
    "core/bff",
    "core.bff",
    "uvicorn",
)

__all__ = [
    "ACTIVE_APP_MARKERS",
    "CONFIG_OVERLAY_ENV",
    "MYSQL_INSERT_BATCH_ROW_CAP",
    "PG_INSERT_BATCH_ROW_CAP",
    "PRE_MIRROR_FILENAME",
    "SQL_PLACEHOLDER_MAX",
    "SYSTEM_CMD_MARKERS",
]