"""Job pipeline runtime defaults (SSOT: conf/defaults.yaml)."""

from __future__ import annotations

from core.infra.job_pipeline.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()

FILE_LOCK_TIMEOUT_SEC: float = float(_CONF["file_lock_timeout_sec"])
DEFAULT_MAX_PENDING: int = int(_CONF["max_pending"])
STALE_AFTER_PROGRESS_SEC: int = int(_CONF["stale_after_progress_sec"])
STALE_AFTER_NO_PROGRESS_SEC: int = int(_CONF["stale_after_no_progress_sec"])

__all__ = [
    "DEFAULT_MAX_PENDING",
    "FILE_LOCK_TIMEOUT_SEC",
    "STALE_AFTER_NO_PROGRESS_SEC",
    "STALE_AFTER_PROGRESS_SEC",
]