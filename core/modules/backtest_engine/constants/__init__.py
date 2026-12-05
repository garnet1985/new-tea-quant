"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

from core.modules.backtest_engine.conf import defaults as load_conf_defaults

_MONITOR = load_conf_defaults().get("schedule_monitor") or {}

DEFAULT_MEMORY_HIGH_WATERMARK: float = float(_MONITOR.get("memory_high_watermark", 0.85))
DEFAULT_MEMORY_LOW_WATERMARK: float = float(_MONITOR.get("memory_low_watermark", 0.60))

__all__ = [
    "DEFAULT_MEMORY_HIGH_WATERMARK",
    "DEFAULT_MEMORY_LOW_WATERMARK",
]