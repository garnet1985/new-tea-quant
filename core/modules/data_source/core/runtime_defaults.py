"""Runtime tunables (SSOT: conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.data_source.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()
_RUN = _CONF.get("run_status") or {}
_PIPELINE = _CONF.get("pipeline") or {}
_BUDGET = _CONF.get("save_memory_budget") or {}

KEEP_RUNS: int = int(_RUN.get("keep_runs", 20))
KEEP_DAYS: int = int(_RUN.get("keep_days", 14))
FAILURE_LINE_CAP: int = int(_RUN.get("failure_line_cap", 200))
SUMMARY_LEN: int = int(_RUN.get("summary_len", 180))

WRITE_CHUNK_ROWS: int = int(_PIPELINE.get("write_chunk_rows", 2000))

WRITE_RESERVE_BYTES: int = int(_BUDGET.get("write_reserve_bytes", 8 * 1024 * 1024))
FALLBACK_BUDGET_BYTES: int = int(_BUDGET.get("fallback_budget_bytes", 64 * 1024 * 1024))
MAX_BUFFER_BYTES: int = int(_BUDGET.get("max_buffer_bytes", 128 * 1024 * 1024))
FALLBACK_RSS_LIMIT_BYTES: int = int(
    _BUDGET.get("fallback_rss_limit_bytes", 512 * 1024 * 1024)
)

__all__ = [
    "FAILURE_LINE_CAP",
    "FALLBACK_BUDGET_BYTES",
    "FALLBACK_RSS_LIMIT_BYTES",
    "KEEP_DAYS",
    "KEEP_RUNS",
    "MAX_BUFFER_BYTES",
    "SUMMARY_LEN",
    "WRITE_CHUNK_ROWS",
    "WRITE_RESERVE_BYTES",
]