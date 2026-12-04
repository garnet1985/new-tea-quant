"""Pairwise analyze thresholds (from conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.series_relation.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()
_pairwise = _CONF.get("pairwise") or {}

MIN_OVERLAP_RELIABLE: int = int(_pairwise.get("min_overlap_reliable", 20))
MIN_OVERLAP_REPORT: int = int(_pairwise.get("min_overlap_report", 8))
WEAK_CORR: float = float(_pairwise.get("weak_corr", 0.2))
DEFAULT_ROLL_WINDOW: int = int(_pairwise.get("default_roll_window", 60))

__all__ = [
    "DEFAULT_ROLL_WINDOW",
    "MIN_OVERLAP_RELIABLE",
    "MIN_OVERLAP_REPORT",
    "WEAK_CORR",
]