"""Module-internal constants (fixed values and conf-backed tunables)."""

from core.modules.analysis.constants.classical import LOGISTIC_MAX_ITER, LOGISTIC_TOL
from core.modules.analysis.constants.ml import (
    DEPENDENCE_BINS,
    DEPENDENCE_TOP,
    DIRECTION_FLAT,
    TEST_RATIO,
)
from core.modules.analysis.constants.ml_packages import ML_OPTIONAL_PACKAGES
from core.modules.analysis.constants.validation import MIN_SAMPLES_PER_FEATURE

__all__ = [
    "DEPENDENCE_BINS",
    "DEPENDENCE_TOP",
    "DIRECTION_FLAT",
    "LOGISTIC_MAX_ITER",
    "LOGISTIC_TOL",
    "MIN_SAMPLES_PER_FEATURE",
    "ML_OPTIONAL_PACKAGES",
    "TEST_RATIO",
]