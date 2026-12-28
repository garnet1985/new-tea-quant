"""按契约读取单股季频财报。"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping

from core.modules.data_contract import ContractIssuer
from core.modules.dashboard.const import STOCK_FINANCE_KEY
from core.modules.dashboard.constants import CHART_FINANCE_KEYS, FINANCE_FIELDS


def finance_field_catalog() -> List[Dict[str, str]]:
    return [
        {"key": key, "label": label, "unit": unit, "group": group}
        for key, label, unit, group in FINANCE_FIELDS
    ]


def load_finance_rows(stock_id: str) -> List[Dict[str, Any]]:
    sid = str(stock_id or "").strip()
    if not sid:
        return []
    contract = ContractIssuer.issue(
        STOCK_FINANCE_KEY,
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


def to_report(row: Mapping[str, Any]) -> Dict[str, Any] | None:
    quarter = str(row.get("quarter") or "").strip()
    if not quarter:
        return None
    values = {key: _number(row.get(key)) for key, _label, _unit, _group in FINANCE_FIELDS}
    return {
        "quarter": quarter,
        "ann_date": str(row.get("ann_date") or "").strip(),
        "values": values,
    }


def list_reports(stock_id: str) -> List[Dict[str, Any]]:
    reports: List[Dict[str, Any]] = []
    for row in load_finance_rows(stock_id):
        report = to_report(row)
        if report:
            reports.append(report)
    reports.sort(key=lambda item: str(item["quarter"]))
    return reports


def chart_finance_events(reports: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """把已披露财报收成 K 线事件。没有披露日的期丢掉。"""
    events: List[Dict[str, Any]] = []
    for report in reports:
        date = str(report.get("ann_date") or "").strip()
        quarter = str(report.get("quarter") or "").strip()
        if not date or not quarter:
            continue
        values = report.get("values") if isinstance(report.get("values"), Mapping) else {}
        events.append(
            {
                "date": date,
                "quarter": quarter,
                "snapshot": {key: values.get(key) for key in CHART_FINANCE_KEYS},
            }
        )
    events.sort(key=lambda item: (str(item["date"]), str(item["quarter"])))
    return events
