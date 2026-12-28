"""把指标结果收成前端 K 线图可用的 series。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from core.modules.dashboard.constants import LINE_COLORS
from core.modules.indicator import field_naming


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return round(number, 4)


def _align(values: Sequence[Any], size: int) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    for idx in range(size):
        raw = values[idx] if idx < len(values) else None
        out.append(_as_float(raw))
    return out


def _skip_sub(name: str, sub_key: str) -> bool:
    token = str(sub_key or "").strip().lower()
    if name == "bbands" and (token.startswith("bbb") or token.startswith("bbp")):
        return True
    return False


def _render(name: str, sub_key: str = "") -> Dict[str, Any]:
    base = str(name or "").strip().lower()
    sub = str(sub_key or "").strip().lower()
    if base in {"sma", "ema", "bbands"}:
        return {"panel": "overlay", "kind": "line"}
    if base == "macd":
        is_hist = "macdh" in sub or sub.endswith("h")
        row = {
            "panel": "macd",
            "kind": "bar" if is_hist else "line",
            "pane_group": "macd:macd",
            "y_axis": {"scale": True},
        }
        if is_hist:
            row["signed"] = True
            row["color"] = "signed"
        return row
    if base in {"rsi", "stoch"}:
        return {
            "panel": "oscillator",
            "kind": "line",
            "pane_group": "oscillator",
            "y_axis": {"min": 0, "max": 100, "scale": True},
        }
    if base in {"atr", "obv"}:
        group = "volind:obv" if base == "obv" else "osc:atr"
        return {
            "panel": "oscillator",
            "kind": "line",
            "pane_group": group,
            "y_axis": {"scale": True},
        }
    return {"panel": "overlay", "kind": "line"}


def _label(name: str, field_key: str, params: Dict[str, Any], sub_key: str = "") -> str:
    length = params.get("length")
    base = str(name or "").upper()
    sub = str(sub_key or "").strip().lower()
    short = {
        "macd": "DIF",
        "macdh": "HIST",
        "macds": "DEA",
        "bbl": "LOWER",
        "bbm": "MID",
        "bbu": "UPPER",
        "stochk": "K",
        "stochd": "D",
    }
    token = sub.split("_")[0] if sub else ""
    if token in short:
        return f"{base} {short[token]}"
    if field_key:
        return str(field_key).upper()
    if length is not None:
        return f"{base}({length})"
    return base or "IND"


def build_indicator_series(
    klines: List[Dict[str, Any]],
    batch: Sequence[Any],
) -> List[Dict[str, Any]]:
    size = len(klines)
    series_out: List[Dict[str, Any]] = []
    color_idx = 0
    for name, cfg, result in batch:
        if not isinstance(cfg, dict):
            cfg = {}
        if isinstance(result, list):
            field_key = field_naming.series_field_name(name, cfg)
            row: Dict[str, Any] = {
                "key": field_key,
                "label": _label(name, field_key, cfg),
                "color": LINE_COLORS[color_idx % len(LINE_COLORS)],
                "data": _align(result, size),
            }
            row.update(_render(name))
            series_out.append(row)
            color_idx += 1
            continue
        if not isinstance(result, dict):
            continue
        for sub_key, sub_values in result.items():
            if not isinstance(sub_values, list):
                continue
            if _skip_sub(name, str(sub_key)):
                continue
            field_key = field_naming.dict_field_name(name, cfg, str(sub_key))
            row = {
                "key": field_key,
                "label": _label(name, field_key, cfg, str(sub_key)),
                "color": LINE_COLORS[color_idx % len(LINE_COLORS)],
                "data": _align(sub_values, size),
            }
            row.update(_render(name, str(sub_key)))
            series_out.append(row)
            color_idx += 1
    return [
        row for row in series_out if any(v is not None for v in row.get("data") or [])
    ]
