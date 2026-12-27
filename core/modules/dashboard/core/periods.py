"""看板可用周期。"""

from __future__ import annotations

from typing import Dict, List

from core.modules.data_contract import ContractIssuer
from core.modules.dashboard.const import ALWAYS_TERMS, STOCK_KLINE_PREFIX
from core.modules.dashboard.constants import TERM_LABELS
from core.modules.dashboard.core.klines import (
    data_key_for_term,
    load_kline_rows,
    term_from_data_key,
)


def _catalog_kline_keys() -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    for entry in ContractIssuer.list_catalog_entries():
        key = str(entry.get("key") or "").strip()
        if not key.startswith(STOCK_KLINE_PREFIX):
            continue
        if not entry.get("per_entity"):
            continue
        term = term_from_data_key(key)
        if not term:
            continue
        label = str(entry.get("display_name") or "").strip() or TERM_LABELS.get(term, term)
        rows.append({"term": term, "data_key": key, "label": label})
    return rows


def list_periods(stock_id: str) -> List[Dict[str, str]]:
    catalog = {row["term"]: row for row in _catalog_kline_keys()}
    out: List[Dict[str, str]] = []
    seen = set()

    for term in ALWAYS_TERMS:
        row = catalog.get(term) or {
            "term": term,
            "data_key": data_key_for_term(term),
            "label": TERM_LABELS.get(term, term),
        }
        if term in TERM_LABELS:
            row = {**row, "label": TERM_LABELS[term]}
        out.append(row)
        seen.add(term)

    sid = str(stock_id or "").strip()
    extras = [
        row
        for term, row in catalog.items()
        if term not in seen
    ]
    extras.sort(key=lambda item: item["term"])
    for row in extras:
        if not sid:
            continue
        if load_kline_rows(sid, row["data_key"]):
            label = TERM_LABELS.get(row["term"], row["label"])
            out.append({**row, "label": label})
    return out
