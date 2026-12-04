"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

from typing import FrozenSet

# userspace/system/config/trace.json 允许覆盖的键
USERSPACE_OVERRIDE_KEYS: FrozenSet[str] = frozenset(
    {
        "target_url",
        "timeout_sec",
        "queue_max",
        "extreme_depth",
        "max_attempts",
        "body_max_bytes",
        "bff_drain_interval_sec",
    }
)

__all__ = ["USERSPACE_OVERRIDE_KEYS"]