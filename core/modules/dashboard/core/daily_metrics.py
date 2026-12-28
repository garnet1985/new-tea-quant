"""按契约读取单股日频基本面指标。"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping

from core.modules.data_contract import ContractIssuer
from core.modules.dashboard.const import STOCK_INDICATORS_DAILY_KEY
from core.modules.dashboard.constants import DAILY_METRIC_FIELDS


def load_daily_metric_rows(stock_id: str) -> List[Dict[str, Any]]:
    sid = str(stock_id or "").strip()
    if not sid:
        return []
    contract = ContractIssuer.issue(
        STOCK_INDICATORS_DAILY_KEY,
        entity_ids=[sid],
        runtime={"entity_ids": [sid]},
        fill_in_data=True,
    )
    data = contract.get_data() if contract.is_loaded else None
    if isinstance(data, Mapping):
        rows = data.get(sid) or []
        return list(rows) if isinstance(rows, list) else []
    if isinstance(data, list):
        return list(data)
    return []


def _number(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return value


def to_daily_metric(row: Mapping[str, Any]) -> Dict[str, Any] | None:
    date = str(row.get("date") or "").strip()
    if not date:
        return None
    out: Dict[str, Any] = {"date": date}
    for key in DAILY_METRIC_FIELDS:
        out[key] = _number(row.get(key))
    return out


def list_daily_metrics(stock_id: str) -> List[Dict[str, Any]]:
    metrics: List[Dict[str, Any]] = []
    for row in load_daily_metric_rows(stock_id):
        item = to_daily_metric(row)
        if item:
            metrics.append(item)
    metrics.sort(key=lambda item: str(item["date"]))
    return metrics
