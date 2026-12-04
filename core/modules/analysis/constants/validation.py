"""Validation thresholds (from conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.analysis.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()
_validation = _CONF.get("validation") or {}

MIN_SAMPLES_PER_FEATURE: int = int(_validation.get("min_samples_per_feature", 10))

__all__ = ["MIN_SAMPLES_PER_FEATURE"]