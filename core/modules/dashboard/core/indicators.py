"""看板指标选择与计算。"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from core.modules.dashboard.const import INDICATOR_KEYS, MAX_INDICATORS
from core.modules.dashboard.constants import INDICATOR_CATALOG
from core.modules.dashboard.core.chart_series import build_indicator_series
from core.modules.indicator import Indicator


def indicator_catalog() -> List[Dict[str, str]]:
    return [
        {"key": key, "label": INDICATOR_CATALOG[key][0]}
        for key in INDICATOR_KEYS
        if key in INDICATOR_CATALOG
    ]


def normalize_indicator_keys(raw: Sequence[Any] | None) -> List[str]:
    keys: List[str] = []
    seen = set()
    for item in raw or []:
        key = str(item or "").strip().lower()
        if not key or key in seen:
            continue
        if key not in INDICATOR_CATALOG:
            raise ValueError(f"不支持的指标: {key}")
        seen.add(key)
        keys.append(key)
    if len(keys) > MAX_INDICATORS:
        raise ValueError(f"指标最多 {MAX_INDICATORS} 个")
    return keys


def compute_indicator_series(
    klines: List[Dict[str, Any]],
    keys: Sequence[str],
) -> List[Dict[str, Any]]:
    if not klines or not keys:
        return []
    cfg: Dict[str, List[Dict[str, Any]]] = {}
    for key in keys:
        _label, part = INDICATOR_CATALOG[key]
        for name, specs in part.items():
            cfg.setdefault(name, []).extend(specs)
    batch = Indicator.compute_batch(klines, cfg)
    return build_indicator_series(klines, batch)
