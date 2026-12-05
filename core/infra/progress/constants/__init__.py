"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

ENV_PROGRESS_DIR = "NTQ_PROGRESS_DIR"
ENV_FLUSH_DELAY = "NTQ_PROGRESS_FLUSH_DELAY"

PYTEST_PROGRESS_SUBDIR = "ntq-progress-pytest"
FALLBACK_PROGRESS_SUBDIR = "ntq-progress"
USERSPACE_PROGRESS_SEGMENT = "progress"

TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
PASSED_STATUSES = frozenset({"completed", "failed"})

__all__ = [
    "ENV_FLUSH_DELAY",
    "ENV_PROGRESS_DIR",
    "FALLBACK_PROGRESS_SUBDIR",
    "PASSED_STATUSES",
    "PYTEST_PROGRESS_SUBDIR",
    "TERMINAL_STATUSES",
    "USERSPACE_PROGRESS_SEGMENT",
]