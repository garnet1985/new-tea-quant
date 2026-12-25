"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

RENEW_PROGRESS_TABLE = "sys_meta_data_renew_progress"
RENEW_PROGRESS_GLOBAL_ENTITY = "_global"
RENEW_PROGRESS_CHECKED_ENTITY = "__checked__"
RENEW_PROGRESS_MARKER_SOURCE = "__renew_progress__"
RENEW_PROGRESS_MARKER_ENTITY = "backfill"
RENEW_PROGRESS_MARKER_DATE = "done"
RENEW_KLINE_TERMS = ("daily", "weekly", "monthly")

__all__ = [
    "RENEW_KLINE_TERMS",
    "RENEW_PROGRESS_CHECKED_ENTITY",
    "RENEW_PROGRESS_GLOBAL_ENTITY",
    "RENEW_PROGRESS_MARKER_DATE",
    "RENEW_PROGRESS_MARKER_ENTITY",
    "RENEW_PROGRESS_MARKER_SOURCE",
    "RENEW_PROGRESS_TABLE",
]