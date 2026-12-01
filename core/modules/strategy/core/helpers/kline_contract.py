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
    if t == "8h":
        return DATA_KEY.STOCK_KLINE_8H
    return DATA_KEY.STOCK_KLINE_DAILY


def kline_term_from_settings(settings: Any) -> str:
    """从 settings 推断 K 线 term：优先 bar_interval，再看 data.base 后缀。"""
    try:
        interval = str(getattr(settings.simulation, "bar_interval", "") or "").strip().lower()
    except Exception:
        interval = ""
    if interval in ("8h",):
        return "8h"
    if interval in ("1d", "d", "day", "daily", ""):
        pass
    else:
        # 未知 interval：仍看 base
        pass
    try:
        base = str(getattr(settings.data, "base_data_key", "") or "").strip().lower()
    except Exception:
        base = ""
    if base.endswith(".8h"):
        return "8h"
    if base.endswith(".weekly"):
        return "weekly"
    if base.endswith(".monthly"):
        return "monthly"
    return "daily"


def _bound_for_term(value: Optional[str], *, term: str, end: bool = False) -> str:
    """日频投影到 ``YYYYMMDD``；``8h`` 保留戳（12 位）或日界扩到 0000/2359。"""
    from core.modules.strategy.core.helpers.trade_date import trade_date_of

    raw = str(value or "").strip()
    if not raw:
        return ""
    t = str(term or "daily").strip().lower() or "daily"
    if t == "8h":
        digits = "".join(ch for ch in raw if ch.isdigit())
        if len(digits) >= 12:
            return digits[:12]
        day = trade_date_of(raw)
        if not day:
            return raw
        return day + ("2359" if end else "0000")
    return trade_date_of(raw) or raw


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
    term_s = str(term or "daily").strip() or "daily"
    runtime: Dict[str, Any] = {"entity_ids": [sid], "term": term_s}
    start_b = _bound_for_term(start, term=term_s, end=False)
    end_b = _bound_for_term(end, term=term_s, end=True)
    if start_b:
        runtime["start"] = start_b
    if end_b:
        runtime["end"] = end_b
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
    "kline_term_from_settings",
    "load_kline_batch",
    "load_kline_latest_date",
    "load_kline_rows",
    "stock_ids_with_kline_on",
]
