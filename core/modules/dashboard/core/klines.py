"""按契约读取单股 K 线。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from core.modules.data_contract import ContractIssuer
from core.modules.dashboard.const import STOCK_KLINE_PREFIX


def term_from_data_key(data_key: str) -> str:
    key = str(data_key or "").strip()
    if key.startswith(STOCK_KLINE_PREFIX):
        return key[len(STOCK_KLINE_PREFIX) :]
    return ""


def data_key_for_term(term: str) -> str:
    token = str(term or "").strip()
    if not token:
        return ""
    return f"{STOCK_KLINE_PREFIX}{token}"


def load_kline_rows(stock_id: str, data_key: str) -> List[Dict[str, Any]]:
    sid = str(stock_id or "").strip()
    key = str(data_key or "").strip()
    if not sid or not key:
        return []
    runtime: Dict[str, Any] = {"entity_ids": [sid]}
    term = term_from_data_key(key)
    if term:
        runtime["term"] = term
    contract = ContractIssuer.issue(
        key,
        entity_ids=[sid],
        runtime=runtime,
        fill_in_data=True,
    )
    data = contract.get_data() if contract.is_loaded else None
    if isinstance(data, Mapping):
        rows = data.get(sid) or []
        return list(rows) if isinstance(rows, list) else []
    if isinstance(data, list):
        return list(data)
    return []


def candle_time(row: Mapping[str, Any]) -> str:
    for field in ("date", "bar_time"):
        raw = str(row.get(field) or "").strip()
        if raw:
            return raw
    return ""


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def to_candle(row: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    stamp = candle_time(row)
    open_ = _as_float(row.get("open"))
    close = _as_float(row.get("close"))
    if not stamp or open_ is None or close is None:
        return None
    high = _as_float(row.get("high"))
    low = _as_float(row.get("low"))
    if high is None:
        high = close
    if low is None:
        low = close
    if high < low:
        high, low = low, high
    out: Dict[str, Any] = {
        "date": stamp,
        "open": round(open_, 2),
        "close": round(close, 2),
        "high": round(high, 2),
        "low": round(low, 2),
    }
    volume = _as_float(row.get("volume"))
    if volume is not None:
        out["volume"] = volume
    pre_close = _as_float(row.get("pre_close"))
    if pre_close is not None:
        out["pre_close"] = round(pre_close, 2)
    return out
