"""策略侧按 ``DATA_KEY`` 拉股票 K 线（不经 ``DataManager.stock.kline``）。

生产路径：**只用** ``settings.data.base.data_key`` 发契约，不按 ``bar_interval``
反推内置 key。轴类型读契约 ``meta.base_time_field``（``date``=日历；``bar_time``=亚日），
**不**靠 key 后缀猜测。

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

_SYSTEM_TERM_BY_KEY = {
    DATA_KEY.STOCK_KLINE_DAILY: "daily",
    DATA_KEY.STOCK_KLINE_WEEKLY: "weekly",
    DATA_KEY.STOCK_KLINE_MONTHLY: "monthly",
    DATA_KEY.STOCK_KLINE_1H: "1h",
}
_SYSTEM_TIME_FIELD_BY_KEY = {
    DATA_KEY.STOCK_KLINE_DAILY: "date",
    DATA_KEY.STOCK_KLINE_WEEKLY: "date",
    DATA_KEY.STOCK_KLINE_MONTHLY: "date",
    DATA_KEY.STOCK_KLINE_1H: "bar_time",
}


def _kline_table() -> Any:
    """K 线表 Model（表级原语；行业务读仍走 ContractIssuer）。"""
    return DataManager().get_table(BaseTableNames.STOCK_KLINES.value)


def kline_data_key(term: str = "daily") -> str:
    """内置 term → 系统 ``DATA_KEY``（演示/测试）。未知 term **禁止**静默回落日线。

    生产回测请直接使用 ``data.base.data_key``，不要靠本函数从周期名猜契约。
    """
    t = str(term or "daily").strip().lower() or "daily"
    if t in ("daily", "1d", "d", "day"):
        return DATA_KEY.STOCK_KLINE_DAILY
    if t == "weekly":
        return DATA_KEY.STOCK_KLINE_WEEKLY
    if t == "monthly":
        return DATA_KEY.STOCK_KLINE_MONTHLY
    if t == "1h":
        return DATA_KEY.STOCK_KLINE_1H
    raise ValueError(
        f"未知内置 K 线 term={term!r}；系统仅映射 daily/weekly/monthly/1h。"
        " 自定义周期请设置 data.base.data_key 为用户契约，勿经本函数反推。"
    )


def base_time_field_for_data_key(data_key: str) -> str:
    """读契约 ``meta.base_time_field``；未注册时退回系统内置表，再否则 ``\"\"``。"""
    key = str(data_key or "").strip()
    if not key:
        return "date"
    try:
        if not ContractIssuer._discovered:
            ContractIssuer._auto_discover()
        decl = ContractIssuer._declarations_cache.get(key) or {}
        meta = decl.get("meta") if isinstance(decl.get("meta"), dict) else {}
        field = str(meta.get("base_time_field") or "").strip()
        if field:
            return field
    except Exception as exc:
        logger.debug("base_time_field_for_data_key lookup failed: %s key=%s", exc, key)
    return _SYSTEM_TIME_FIELD_BY_KEY.get(key, "")


def is_calendar_kline_data_key(data_key: str) -> bool:
    """日历轴：``base_time_field == \"date\"``。未知字段默认按日历（与缺省日 K 一致）。"""
    field = base_time_field_for_data_key(data_key)
    if not field:
        return True
    return field == "date"


def runtime_term_for_data_key(data_key: str) -> str:
    """仅系统内置 ``stock.kline.*`` 注入表内 ``term``；用户契约不注入。"""
    return _SYSTEM_TERM_BY_KEY.get(str(data_key or "").strip(), "")


def base_data_key_from_settings(settings: Any) -> str:
    """生产取数 SSOT：``data.base.data_key``，缺省日 K。"""
    try:
        key = str(getattr(settings.data, "base_data_key", "") or "").strip()
    except Exception:
        key = ""
    return key or DATA_KEY.STOCK_KLINE_DAILY


def _bound_for_data_key(value: Optional[str], *, data_key: str, end: bool = False) -> str:
    """日历契约 → ``YYYYMMDD``；亚日契约 → 12 位戳或日界 0000/2359。"""
    from core.modules.strategy.core.helpers.trade_date import trade_date_of

    raw = str(value or "").strip()
    if not raw:
        return ""
    if is_calendar_kline_data_key(data_key):
        return trade_date_of(raw) or raw
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) >= 12:
        return digits[:12]
    day = trade_date_of(raw)
    if not day:
        return raw
    return day + ("2359" if end else "0000")


def load_kline_rows(
    stock_id: str,
    *,
    data_key: str = "",
    start: Optional[str] = None,
    end: Optional[str] = None,
    amount: Optional[int] = None,
    direction: int = -1,
) -> List[Dict[str, Any]]:
    """单股 K 线行列表；``data_key`` 为契约身份。失败返回 ``[]``。"""
    sid = str(stock_id or "").strip()
    if not sid:
        return []
    key = str(data_key or "").strip() or DATA_KEY.STOCK_KLINE_DAILY
    runtime: Dict[str, Any] = {"entity_ids": [sid]}
    term_s = runtime_term_for_data_key(key)
    if term_s:
        runtime["term"] = term_s
    start_b = _bound_for_data_key(start, data_key=key, end=False)
    end_b = _bound_for_data_key(end, data_key=key, end=True)
    if start_b:
        runtime["start"] = start_b
    if end_b:
        runtime["end"] = end_b
    if amount is not None:
        runtime["amount"] = int(amount)
        runtime["direction"] = int(direction)
    try:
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
    except Exception as exc:
        logger.warning(
            "load_kline_rows 失败: stock_id=%s data_key=%s start=%s end=%s amount=%s error=%s",
            sid,
            key,
            start,
            end,
            amount,
            exc,
        )
        return []


def load_kline_batch(
    entity_ids: Sequence[str],
    *,
    data_key: str = "",
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """多股 K 线；失败返回各 id 空列表或 ``{}``。"""
    ids = [str(x).strip() for x in entity_ids if str(x).strip()]
    if not ids:
        return {}
    key = str(data_key or "").strip() or DATA_KEY.STOCK_KLINE_DAILY
    runtime: Dict[str, Any] = {"entity_ids": ids}
    term_s = runtime_term_for_data_key(key)
    if term_s:
        runtime["term"] = term_s
    if start is not None and str(start).strip():
        runtime["start"] = _bound_for_data_key(start, data_key=key, end=False)
    if end is not None and str(end).strip():
        runtime["end"] = _bound_for_data_key(end, data_key=key, end=True)
    try:
        contract = ContractIssuer.issue(
            key,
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
        logger.error("load_kline_batch 失败: n=%s data_key=%s error=%s", len(ids), key, exc, exc_info=True)
        return {sid: [] for sid in ids}


def load_kline_latest_date(term: str = "daily", as_of: str = "") -> str:
    """全市场指定周期最新 K 线日（YYYYMMDD）；失败返回 ``\"\"``。

    ``as_of`` 给出时，只取不晚于该日的最大日期。
    """
    try:
        model = _kline_table()
        if model is None:
            return ""
        return str(
            model.load_latest_date(str(term or "daily"), as_of=str(as_of or "")) or ""
        ).strip()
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
    "base_data_key_from_settings",
    "base_time_field_for_data_key",
    "is_calendar_kline_data_key",
    "kline_data_key",
    "load_kline_batch",
    "load_kline_latest_date",
    "load_kline_rows",
    "runtime_term_for_data_key",
    "stock_ids_with_kline_on",
]
