"""策略侧按 ``DATA_KEY`` 拉股票 K 线（不经 ``DataManager.stock.kline``）。

边界: ContractIssuer 发行与取行；最新日 / 当日宇宙经 contract 同级 ``_table_io``；
不负责复权算法或回放。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.data_manager import DataManager
from core.modules.data_manager.base_tables import BaseTableNames

logger = logging.getLogger(__name__)


def _kline_table() -> Any:
    """K 线表 Model（表级原语；行业务读仍走 ContractIssuer）。"""
    return DataManager().get_table(BaseTableNames.STOCK_KLINES.value)


def kline_data_key(term: str = "daily") -> str:
    t = str(term or "daily").strip().lower()
    if t == "weekly":
        return DATA_KEY.STOCK_KLINE_WEEKLY
    if t == "monthly":
        return DATA_KEY.STOCK_KLINE_MONTHLY
    return DATA_KEY.STOCK_KLINE_DAILY


def load_kline_rows(
    stock_id: str,
    *,
    start: Optional[str] = None,
    end: Optional[str] = None,
    amount: Optional[int] = None,
    direction: int = -1,
    term: str = "daily",
) -> List[Dict[str, Any]]:
    """单股 K 线行列表；失败返回 ``[]``。"""
    sid = str(stock_id or "").strip()
    if not sid:
        return []
    runtime: Dict[str, Any] = {"entity_ids": [sid], "term": str(term or "daily")}
    if start is not None and str(start).strip():
        runtime["start"] = str(start).strip()
    if end is not None and str(end).strip():
        runtime["end"] = str(end).strip()
    if amount is not None:
        runtime["amount"] = int(amount)
        runtime["direction"] = int(direction)
    try:
        contract = ContractIssuer.issue(
            kline_data_key(term),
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
    except Exception as exc:
        logger.warning(
            "load_kline_rows 失败: stock_id=%s start=%s end=%s amount=%s error=%s",
            sid,
            start,
            end,
            amount,
            exc,
        )
        return []


def load_kline_batch(
    entity_ids: Sequence[str],
    *,
    start: Optional[str] = None,
    end: Optional[str] = None,
    term: str = "daily",
) -> Dict[str, List[Dict[str, Any]]]:
    """多股 K 线；失败返回各 id 空列表或 ``{}``。"""
    ids = [str(x).strip() for x in entity_ids if str(x).strip()]
    if not ids:
        return {}
    runtime: Dict[str, Any] = {"entity_ids": ids, "term": str(term or "daily")}
    if start is not None and str(start).strip():
        runtime["start"] = str(start).strip()
    if end is not None and str(end).strip():
        runtime["end"] = str(end).strip()
    try:
        contract = ContractIssuer.issue(
            kline_data_key(term),
            entity_ids=ids,
            runtime=runtime,
            fill_in_data=True,
        )
        data = contract.get_data() if contract.is_loaded else None
        if not isinstance(data, Mapping):
            return {sid: [] for sid in ids}
        out: Dict[str, List[Dict[str, Any]]] = {}
        for sid in ids:
            rows = data.get(sid) or []
            out[sid] = list(rows) if isinstance(rows, list) else []
        return out
    except Exception as exc:
        logger.error("load_kline_batch 失败: n=%s error=%s", len(ids), exc, exc_info=True)
        return {sid: [] for sid in ids}


def load_kline_latest_date(term: str = "daily") -> str:
    """全市场指定周期最新 K 线日（YYYYMMDD）；失败返回 ``\"\"``。"""
    try:
        model = _kline_table()
        if model is None:
            return ""
        return str(model.load_latest_date(str(term or "daily")) or "").strip()
    except Exception as exc:
        logger.debug("load_kline_latest_date failed: %s", exc)
        return ""


def stock_ids_with_kline_on(date: str, *, term: str = "daily") -> List[str]:
    """给定交易日有指定周期 K 线的股票 id（排序去重）。"""
    day = str(date or "").strip()
    if not day:
        return []
    t = str(term or "daily").strip() or "daily"
    try:
        model = _kline_table()
        if model is None:
            return []
        rows = model.load_by_date(day) or []
    except Exception as exc:
        logger.debug("stock_ids_with_kline_on failed: date=%s error=%s", day, exc)
        return []
    ids = {
        str(row.get("id") or "").strip()
        for row in rows
        if isinstance(row, Mapping)
        and str(row.get("id") or "").strip()
        and (not t or str(row.get("term") or "daily").strip() == t)
    }
    return sorted(ids)


__all__ = [
    "kline_data_key",
    "load_kline_batch",
    "load_kline_latest_date",
    "load_kline_rows",
    "stock_ids_with_kline_on",
]
