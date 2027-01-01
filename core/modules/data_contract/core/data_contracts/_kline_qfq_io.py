"""股票 K 线前复权读路径（表级 IO + 内存合并；供 contract loader / DM shim 共用）。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.infra.utils import Utils

logger = logging.getLogger(__name__)

PRICE_FIELDS = ["open", "close", "high", "low", "pre_close"]


def normalize_date(date_str: Optional[str]) -> Optional[str]:
    return Utils.date.normalize_str(date_str)


def load_raw_klines(
    kline_model: Any,
    stock_id: str,
    term: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
) -> List[Dict[str, Any]]:
    conditions = ["id = %s"]
    params: List[Any] = [stock_id]
    if term:
        conditions.append("term = %s")
        params.append(term)
    if start_date:
        conditions.append("date >= %s")
        params.append(start_date)
    if end_date:
        conditions.append("date <= %s")
        params.append(end_date)
    return list(
        kline_model.load(
            " AND ".join(conditions), tuple(params), order_by="date ASC"
        )
        or []
    )


def load_latest_raw_close(kline_model: Any, stock_id: str) -> Optional[float]:
    """该股最近一根日线未复权收盘价。锚点校验用，不受查询窗口裁剪。"""
    if not kline_model or not stock_id:
        return None
    rows = (
        kline_model.load(
            "id = %s AND term = %s",
            (stock_id, "daily"),
            order_by="date DESC",
            limit=1,
        )
        or []
    )
    if not rows:
        return None
    try:
        close = float(rows[0].get("close"))
    except (TypeError, ValueError):
        return None
    return close if close > 0 else None


def load_adj_events(adj_model: Any, stock_id: str) -> List[Dict[str, Any]]:
    if not adj_model:
        return []
    return list(
        adj_model.load("id = %s", (stock_id,), order_by="event_date ASC") or []
    )


def load_adj_events_batch(
    adj_model: Any, stock_ids: Sequence[str]
) -> Dict[str, List[Dict[str, Any]]]:
    ids = [str(s).strip() for s in stock_ids if str(s).strip()]
    result: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in ids}
    if not ids or not adj_model:
        return result
    placeholders = ",".join(["%s"] * len(ids))
    all_events = (
        adj_model.load(
            f"id IN ({placeholders})",
            tuple(ids),
            order_by="id ASC, event_date ASC",
        )
        or []
    )
    for event in all_events:
        sid = event.get("id")
        if sid in result:
            result[sid].append(event)
    return result


def latest_factor_from_events(events: Sequence[Mapping[str, Any]]) -> float:
    if not events:
        return 1.0
    return events[-1].get("factor") or 1.0


def _anchors_on_mixed_scale(
    *,
    latest_raw_close: Optional[float],
    raw_anchor: float,
    qfq_anchor: float,
    global_offset: float,
) -> bool:
    """最新 raw 已落在前复权一侧、且离未复权锚点更远：锚点不是同一价格尺度。"""
    if latest_raw_close is None or latest_raw_close <= 0:
        return False
    if abs(global_offset) < 0.02:
        return False
    dist_raw = abs(latest_raw_close - raw_anchor)
    dist_qfq = abs(latest_raw_close - qfq_anchor)
    return dist_qfq + 0.02 < dist_raw


def resolve_global_qfq_context(
    events: Sequence[Mapping[str, Any]],
    *,
    factor_latest: float,
    latest_raw_close: Optional[float] = None,
) -> Dict[str, Any]:
    if not events or factor_latest <= 0:
        return {"use_global_offset": False, "global_offset": 0.0}

    latest = events[-1]
    qfq_anchor = latest.get("qfq_anchor")
    raw_anchor = latest.get("raw_anchor")
    if qfq_anchor is not None and raw_anchor is not None:
        factor_n = latest.get("factor") or 1.0
        if factor_n <= 0:
            factor_n = 1.0
        raw_anchor_f = float(raw_anchor)
        qfq_anchor_f = float(qfq_anchor)
        global_offset = qfq_anchor_f - raw_anchor_f * float(factor_n) / factor_latest
        if _anchors_on_mixed_scale(
            latest_raw_close=latest_raw_close,
            raw_anchor=raw_anchor_f,
            qfq_anchor=qfq_anchor_f,
            global_offset=global_offset,
        ):
            logger.warning(
                "最新复权锚点尺度不一致，全局 offset 按 0: stock=%s event_date=%s raw=%s qfq=%s latest_raw=%s",
                latest.get("id"),
                latest.get("event_date"),
                raw_anchor_f,
                qfq_anchor_f,
                latest_raw_close,
            )
            global_offset = 0.0
        return {
            "use_global_offset": True,
            "global_offset": global_offset,
        }

    logger.warning(
        "最新复权事件缺少 anchor，无法折算全局 offset: stock=%s event_date=%s",
        latest.get("id"),
        latest.get("event_date"),
    )
    return {"use_global_offset": False, "global_offset": 0.0}


def qfq_price_global_offset(
    raw_price: float,
    *,
    factor_eff: float,
    factor_latest: float,
    global_offset: float,
) -> float:
    if factor_latest <= 0:
        return raw_price
    return raw_price * factor_eff / factor_latest + global_offset


def qfq_price_from_diff_fallback(
    raw_price: float,
    *,
    factor_eff: float,
    factor_latest: float,
    qfq_diff: float,
) -> float:
    if factor_latest <= 0:
        return raw_price
    return raw_price * factor_eff / factor_latest + qfq_diff


def snapshot_raw_prices(kline: Dict[str, Any]) -> None:
    existing = kline.get("raw")
    if isinstance(existing, dict) and existing:
        return
    raw: Dict[str, Any] = {}
    for field in PRICE_FIELDS:
        if field in kline:
            raw[field] = kline.get(field)
    kline["raw"] = raw


def attach_hfq_and_factor(kline: Dict[str, Any], factor_eff: float) -> None:
    f = float(factor_eff) if factor_eff and float(factor_eff) > 0 else 1.0
    raw_prices = kline.get("raw") if isinstance(kline.get("raw"), dict) else {}
    hfq: Dict[str, float] = {}
    for field in PRICE_FIELDS:
        raw_value = raw_prices.get(field)
        if raw_value is None:
            continue
        hfq[field] = float(raw_value) * f
    kline["hfq"] = hfq
    kline["adj_factor"] = f


def apply_qfq_from_event_info(
    kline: Dict[str, Any],
    info: Mapping[str, Any],
    *,
    factor_latest: float,
    global_qfq_context: Optional[Mapping[str, Any]] = None,
) -> None:
    snapshot_raw_prices(kline)

    event = info.get("event")
    if not event:
        attach_hfq_and_factor(kline, 1.0)
        return

    factor_eff = event.get("factor") or 1.0
    if factor_eff <= 0:
        factor_eff = 1.0

    raw_prices = kline.get("raw") if isinstance(kline.get("raw"), dict) else {}
    ctx = global_qfq_context or {"use_global_offset": False, "global_offset": 0.0}
    try:
        if ctx.get("use_global_offset"):
            global_offset = float(ctx.get("global_offset") or 0.0)
            for field in PRICE_FIELDS:
                raw_value = raw_prices.get(field, kline.get(field))
                if raw_value is None:
                    kline[field] = None
                    continue
                kline[field] = qfq_price_global_offset(
                    float(raw_value),
                    factor_eff=factor_eff,
                    factor_latest=factor_latest,
                    global_offset=global_offset,
                )
            return

        qfq_anchor = event.get("qfq_anchor")
        raw_anchor = event.get("raw_anchor")
        has_anchor = qfq_anchor is not None and raw_anchor is not None

        if not has_anchor:
            stock_id = event.get("id") or kline.get("id")
            event_date = event.get("event_date")
            logger.warning(
                "复权事件缺少 anchor，应急回退 qfq_diff: stock=%s event_date=%s",
                stock_id,
                event_date,
            )
            qfq_diff = info.get("qfq_diff")
            if qfq_diff is None:
                qfq_diff = event.get("qfq_diff")
            if qfq_diff is None:
                qfq_diff = 0.0

            for field in PRICE_FIELDS:
                raw_value = raw_prices.get(field, kline.get(field))
                if raw_value is None:
                    kline[field] = None
                    continue
                kline[field] = qfq_price_from_diff_fallback(
                    float(raw_value),
                    factor_eff=factor_eff,
                    factor_latest=factor_latest,
                    qfq_diff=float(qfq_diff),
                )
            return

        for field in PRICE_FIELDS:
            raw_value = raw_prices.get(field, kline.get(field))
            if raw_value is None:
                kline[field] = None
                continue
            kline[field] = qfq_price_global_offset(
                float(raw_value),
                factor_eff=factor_eff,
                factor_latest=factor_latest,
                global_offset=0.0,
            )
    finally:
        attach_hfq_and_factor(kline, factor_eff)


def effective_event_map_in_memory(
    *,
    raw_rows: Sequence[Mapping[str, Any]],
    events: Sequence[Mapping[str, Any]],
    is_strict: bool,
) -> Dict[str, Dict[str, Any]]:
    normalized_dates = sorted(
        {
            d
            for d in (normalize_date(r.get("date")) for r in raw_rows)
            if d is not None
        }
    )
    if not normalized_dates:
        return {}

    max_date = normalized_dates[-1]
    filtered = [
        e
        for e in events
        if normalize_date(e.get("event_date")) is not None
        and normalize_date(e.get("event_date")) <= max_date
    ]
    earliest_event = None if is_strict else (events[0] if events else None)

    out: Dict[str, Dict[str, Any]] = {}
    event_idx = 0
    latest_event = None
    n = len(filtered)
    for d in normalized_dates:
        while event_idx < n:
            ed = normalize_date(filtered[event_idx].get("event_date"))
            if ed is not None and ed <= d:
                latest_event = filtered[event_idx]
                event_idx += 1
            else:
                break

        selected = latest_event
        inferred = False
        if selected is None and (not is_strict) and earliest_event is not None:
            selected = earliest_event
            inferred = True

        if selected is None:
            out[d] = {
                "event": None,
                "qfq_diff": 0.0,
                "is_adjusted": False,
                "is_inferred": False,
            }
        else:
            qfq_diff = selected.get("qfq_diff") or 0.0
            out[d] = {
                "event": selected,
                "qfq_diff": qfq_diff,
                "is_adjusted": True,
                "is_inferred": inferred,
            }
    return out


def merge_qfq_from_raw_and_events(
    *,
    stock_id: str,
    term: str = "daily",
    raw_rows: Sequence[Mapping[str, Any]],
    events: Sequence[Mapping[str, Any]],
    is_strict: bool = False,
    latest_raw_close: Optional[float] = None,
) -> List[Dict[str, Any]]:
    del term  # 签名与旧 KlineService 对齐
    if not raw_rows:
        return []

    event_map = effective_event_map_in_memory(
        raw_rows=raw_rows,
        events=events,
        is_strict=is_strict,
    )
    factor_latest = latest_factor_from_events(events)
    global_qfq_context = resolve_global_qfq_context(
        events,
        factor_latest=factor_latest,
        latest_raw_close=latest_raw_close,
    )
    qfq_klines: List[Dict[str, Any]] = []
    for row in raw_rows:
        qfq_kline = dict(row)
        date_key = normalize_date(qfq_kline.get("date"))
        info = event_map.get(
            date_key,
            {
                "event": None,
                "qfq_diff": 0.0,
                "is_adjusted": False,
                "is_inferred": False,
            },
        )
        apply_qfq_from_event_info(
            qfq_kline,
            info,
            factor_latest=factor_latest,
            global_qfq_context=global_qfq_context,
        )
        qfq_klines.append(qfq_kline)
    return qfq_klines


def load_qfq_split_rows(
    *,
    kline_model: Any,
    adj_model: Any,
    stock_id: str,
    term: str = "daily",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    is_strict: bool = False,
) -> List[Dict[str, Any]]:
    start_date = normalize_date(start_date)
    end_date = normalize_date(end_date)
    raw_klines = load_raw_klines(kline_model, stock_id, term, start_date, end_date)
    if not raw_klines:
        return []
    events = load_adj_events(adj_model, stock_id)
    return merge_qfq_from_raw_and_events(
        stock_id=stock_id,
        term=term,
        raw_rows=raw_klines,
        events=events,
        is_strict=is_strict,
        latest_raw_close=load_latest_raw_close(kline_model, stock_id),
    )


def load_qfq_batch_rows(
    *,
    kline_model: Any,
    adj_model: Any,
    stock_ids: Sequence[str],
    term: str = "daily",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    ids = [str(s).strip() for s in stock_ids if str(s).strip()]
    if not ids:
        return {}

    start_date = normalize_date(start_date)
    end_date = normalize_date(end_date)

    placeholders = ",".join(["%s"] * len(ids))
    conditions = [f"id IN ({placeholders})"]
    params: List[Any] = list(ids)
    if term:
        conditions.append("term = %s")
        params.append(term)
    if start_date:
        conditions.append("date >= %s")
        params.append(start_date)
    if end_date:
        conditions.append("date <= %s")
        params.append(end_date)

    all_klines = kline_model.load(
        " AND ".join(conditions),
        tuple(params),
        order_by="id ASC, date ASC",
    )
    result: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in ids}
    for kline in all_klines or []:
        sid = kline.get("id")
        if sid in result:
            result[sid].append(kline)

    adj_by_stock = load_adj_events_batch(adj_model, ids)
    for sid in ids:
        klines = result.get(sid) or []
        if not klines:
            continue
        result[sid] = merge_qfq_from_raw_and_events(
            stock_id=sid,
            term=term,
            raw_rows=klines,
            events=adj_by_stock.get(sid) or [],
            latest_raw_close=load_latest_raw_close(kline_model, sid),
        )
    return result


__all__ = [
    "PRICE_FIELDS",
    "apply_qfq_from_event_info",
    "load_qfq_batch_rows",
    "load_qfq_split_rows",
    "merge_qfq_from_raw_and_events",
    "normalize_date",
]
