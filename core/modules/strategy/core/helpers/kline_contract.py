"""策略侧按 ``DATA_KEY`` 拉股票 K 线（不经 ``DataManager.stock.kline``）。

边界: 只负责 ContractIssuer 发行与取行；不负责复权算法或回放。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY

logger = logging.getLogger(__name__)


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


__all__ = ["kline_data_key", "load_kline_batch", "load_kline_rows"]
