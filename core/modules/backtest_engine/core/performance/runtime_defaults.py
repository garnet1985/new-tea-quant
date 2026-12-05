"""Performance tunables (SSOT: conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.backtest_engine.conf import defaults as load_conf_defaults

_SLICE = load_conf_defaults().get("slice_performance") or {}

DEFAULT_SLICE_OPEN_DAYS: int = int(_SLICE.get("slice_open_days", 20))
DEFAULT_PRELOAD_DEPTH: int = int(_SLICE.get("preload_depth", 0))

__all__ = ["DEFAULT_PRELOAD_DEPTH", "DEFAULT_SLICE_OPEN_DAYS"]