"""ML pipeline tunables (from conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.analysis.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()
_ml = _CONF.get("ml") or {}

TEST_RATIO: float = float(_ml.get("test_ratio", 0.2))
DIRECTION_FLAT: float = float(_ml.get("direction_flat", 0.005))
DEPENDENCE_TOP: int = int(_ml.get("dependence_top", 3))
DEPENDENCE_BINS: int = int(_ml.get("dependence_bins", 5))

__all__ = [
    "DEPENDENCE_BINS",
    "DEPENDENCE_TOP",
    "DIRECTION_FLAT",
    "TEST_RATIO",
]