"""Classical model tunables (from conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.analysis.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()
_classical = _CONF.get("classical") or {}

LOGISTIC_MAX_ITER: int = int(_classical.get("logistic_max_iter", 100))
LOGISTIC_TOL: float = float(_classical.get("logistic_tol", 1e-8))

__all__ = ["LOGISTIC_MAX_ITER", "LOGISTIC_TOL"]