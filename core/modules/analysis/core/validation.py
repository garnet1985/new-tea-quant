"""矩阵输入校验（classical / ML 共用）。"""

from __future__ import annotations

from typing import Any, Dict, Sequence

from core.modules.analysis.constants.validation import MIN_SAMPLES_PER_FEATURE


def validate_feature_matrix(
    feature_matrix: Sequence[Sequence[float]],
    feature_names: Sequence[str],
    target: Sequence[Any],
    *,
    min_samples: int,
) -> Dict[str, Any]:
    n = len(feature_matrix)
    p = len(feature_names)
    if p == 0:
        return {"ok": False, "status": "skipped", "reason": "no_features"}
    if n != len(target):
        return {
            "ok": False,
            "status": "skipped",
            "reason": "length_mismatch",
            "n": n,
        }
    if n < min_samples:
        return {
            "ok": False,
            "status": "skipped",
            "reason": "insufficient_samples",
            "n": n,
            "min_samples": min_samples,
        }
    if n // p < MIN_SAMPLES_PER_FEATURE:
        return {
            "ok": False,
            "status": "skipped",
            "reason": "insufficient_samples_per_feature",
            "n": n,
            "n_features": p,
            "min_ratio": MIN_SAMPLES_PER_FEATURE,
        }
    return {"ok": True, "n": n, "n_features": p}
