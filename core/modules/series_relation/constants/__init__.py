"""Module-internal constants."""

from core.modules.series_relation.constants.pairwise import (
    DEFAULT_ROLL_WINDOW,
    MIN_OVERLAP_RELIABLE,
    MIN_OVERLAP_REPORT,
    WEAK_CORR,
)
from core.modules.series_relation.constants.report_format import (
    DIGITS_COEF,
    DIGITS_CORR,
    DIGITS_PCT,
)

__all__ = [
    "DEFAULT_ROLL_WINDOW",
    "DIGITS_COEF",
    "DIGITS_CORR",
    "DIGITS_PCT",
    "MIN_OVERLAP_RELIABLE",
    "MIN_OVERLAP_REPORT",
    "WEAK_CORR",
]