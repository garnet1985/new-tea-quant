"""决策者会话 → FED DTO（页面字段在此命名，不进 Strategy facade）。"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence

from core.bff.APIs.strategy.helpers.indicator_chart_catalog import (
    apply_render_fields,
    format_indicator_label,
    next_indicator_color,
    resolve_indicator_render_from_column,
    should_skip_chart_series,
)

_OHLCV_KEYS = ("date", "open", "high", "low", "close", "volume")


def _json_number(raw: Any) -> Optional[float]:
    """浏览器 JSON.parse 不能吃 NaN/Inf；与 price factor 单股图同一条。"""
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    return value


def _round_price(raw: Any) -> Optional[float]:
    value = _json_number(raw)
    if value is None:
        return None
    return round(value, 2)


def _sanitize_cell(raw: Any) -> Any:
    if isinstance(raw, bool) or raw is None:
        return raw
    if isinstance(raw, (int, float)):
        return _json_number(raw)
    return raw


def _sanitize_row(row: Any) -> Dict[str, Any]:
    if not isinstance(row, dict):
        return {}
    return {str(key): _sanitize_cell(value) for key, value in row.items()}


def _normalize_ymd(raw: Any) -> str:
    text = "".join(ch for ch in str(raw or "").strip() if ch.isdigit())
    if len(text) >= 8:
        return text[:8]
    return ""


def _normalize_bar_stamp(raw: Any) -> str:
    """K 线类别轴：优先完整事件戳 ``YYYYMMDDHHMM``，否则日历日 ``YYYYMMDD``。"""
    text = "".join(ch for ch in str(raw or "").strip() if ch.isdigit())
    if len(text) >= 12:
        return text[:12]
    if len(text) >= 8:
        return text[:8]
    return ""


def _candle_from_row(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    date = _normalize_bar_stamp(row.get("bar_time") or row.get("date"))
    open_ = _round_price(row.get("open"))
    close = _round_price(row.get("close"))
    if not date or open_ is None or close is None:
        return None
    high = _round_price(row.get("high"))
    low = _round_price(row.get("low"))
    if high is None:
        high = close
    if low is None:
        low = close
    if high < low:
        high, low = low, high
    volume = _json_number(row.get("volume"))
    out: Dict[str, Any] = {
        "date": date,
        "open": open_,
        "close": close,
        "high": high,
        "low": low,
    }
    if volume is not None:
        out["volume"] = volume
    raw = row.get("raw")
    if isinstance(raw, dict):
        raw_out: Dict[str, float] = {}
        raw_close = _round_price(raw.get("close"))
        raw_pre_close = _round_price(raw.get("pre_close"))
        if raw_close is not None:
            raw_out["close"] = raw_close
        if raw_pre_close is not None:
            raw_out["pre_close"] = raw_pre_close
        if raw_out:
            out["raw"] = raw_out
    return out


def _indicator_series_from_rows(
    columns: Sequence[str],
    rows: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    extra = [
        str(col).strip()
        for col in columns
        if str(col).strip() and str(col).strip() not in _OHLCV_KEYS
    ]
    series: List[Dict[str, Any]] = []
    for index, col in enumerate(extra):
        if should_skip_chart_series(field_key=col):
            continue
        data = [_json_number(row.get(col)) for row in rows]
        if not any(value is not None for value in data):
            continue
        render = resolve_indicator_render_from_column(col)
        row: Dict[str, Any] = {
            "key": col,
            "label": format_indicator_label("", field_key=col),
            "color": next_indicator_color(index),
            "data": data,
        }
        apply_render_fields(row, render)
        if render.get("signed") and row.get("kind") == "bar":
            row["color"] = "signed"
        series.append(row)
    return series


def _stats_dict(raw: Any) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return {
            "sample_size": int(raw.get("sample_size") or 0),
            "wins": int(raw.get("wins") or 0),
            "win_rate": _json_number(raw.get("win_rate")),
            "avg_roi": _json_number(raw.get("avg_roi")),
        }
    to_dict = getattr(raw, "to_dict", None)
    if callable(to_dict):
        return _stats_dict(to_dict())
    return {
        "sample_size": int(getattr(raw, "sample_size", 0) or 0),
        "wins": int(getattr(raw, "wins", 0) or 0),
        "win_rate": _json_number(getattr(raw, "win_rate", None)),
        "avg_roi": _json_number(getattr(raw, "avg_roi", None)),
    }


def _lot_size(engine: Any, entity_id: str) -> Optional[int]:
    alloc = getattr(engine, "allocation", None)
    fn = getattr(alloc, "min_buy_shares", None)
    if not callable(fn):
        return None
    try:
        n = int(fn(str(entity_id or "")) or 0)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _lot_step(engine: Any, entity_id: str, min_lot: Optional[int]) -> Optional[int]:
    alloc = getattr(engine, "allocation", None)
    fn = getattr(alloc, "lot_step_for_stock", None)
    if callable(fn):
        try:
            n = int(fn(str(entity_id or "")) or 0)
        except (TypeError, ValueError):
            n = 0
        if n > 0:
            return n
    return min_lot if min_lot and min_lot > 0 else None


_ALLOCATION_MODES = frozenset({"equal_capital", "equal_shares", "kelly"})


def _t(key: str, **vars: object) -> str:
    from core.infra.locale import Locale

    text = Locale.t(key)
    for name, value in vars.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def _allocation_mode(alloc: Any) -> str:
    mode = str(getattr(alloc, "mode", "") or "").strip().lower()
    if mode == "custom":
        return "equal_capital"
    return mode if mode in _ALLOCATION_MODES else ""


def _ticker_win_rate(opp: Any) -> Optional[float]:
    stats = getattr(opp, "ticker_stats", None)
    if stats is None:
        return None
    sample = int(getattr(stats, "sample_size", 0) or 0)
    win_rate = getattr(stats, "win_rate", None)
    if sample <= 0 or win_rate is None:
        return None
    try:
        return float(win_rate)
    except (TypeError, ValueError):
        return None


def _suggested_basis(alloc: Any, *, win_rate: Optional[float]) -> str:
    mode = _allocation_mode(alloc)
    if mode == "equal_capital":
        capital = float(getattr(alloc, "per_trade_capital", 0.0) or 0.0)
        if capital > 0:
            return _t(
                "bff.decision.basis.equal_capital_cash",
                capital=f"{capital:,.0f}",
            )
        return _t("bff.decision.basis.equal_capital")
    if mode == "equal_shares":
        lots = int(getattr(alloc, "lots_per_trade", 1) or 1)
        return _t("bff.decision.basis.equal_shares_lots", lots=lots)
    if mode == "kelly":
        frac = float(getattr(alloc, "kelly_fraction", 0.5) or 0.0)
        if win_rate is None:
            cash = float(getattr(alloc, "default_cash", 0.0) or 0.0)
            shares = int(getattr(alloc, "default_shares", 0) or 0)
            if cash > 0:
                return _t(
                    "bff.decision.basis.kelly_default_cash",
                    cash=f"{cash:,.0f}",
                )
            if shares > 0:
                return _t(
                    "bff.decision.basis.kelly_default_shares",
                    shares=shares,
                )
            return _t("bff.decision.basis.kelly_no_sample")
        return _t(
            "bff.decision.basis.kelly_win_rate",
            win_rate=f"{win_rate * 100:.0f}",
            frac=f"{frac:g}",
        )
    return ""


def _suggested_shares(engine: Any, opp: Any) -> Optional[int]:
    alloc = getattr(engine, "allocation", None)
    account = getattr(engine, "account", None)
    mode = _allocation_mode(alloc)
    fn = getattr(alloc, "suggest_shares", None)
    if not callable(fn) or account is None or not mode:
        return None
    win_rate = _ticker_win_rate(opp)
    try:
        n = int(
            fn(
                account,
                float(getattr(opp, "entry_price_raw", 0.0) or 0.0),
                str(getattr(opp, "entity_id", "") or ""),
                win_rate=win_rate,
            )
            or 0
        )
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _suggested_cash(alloc: Any, opp: Any, shares: Optional[int]) -> Optional[float]:
    mode = _allocation_mode(alloc)
    if mode == "equal_capital":
        capital = float(getattr(alloc, "per_trade_capital", 0.0) or 0.0)
        return capital if capital > 0 else None
    if shares is None or int(shares) <= 0:
        return None
    price = float(getattr(opp, "entry_price_raw", 0.0) or 0.0)
    if price <= 0:
        return None
    return round(float(shares) * price, 2)


def _status_tags(raw: Any) -> List[str]:
    if not isinstance(raw, (list, tuple)):
        return []
    out: List[str] = []
    for item in raw:
        tag = str(item or "").strip().lower()
        if tag and tag not in out:
            out.append(tag)
    return out


def _opportunity_dict(opp: Any, engine: Any = None) -> Dict[str, Any]:
    ticker = getattr(opp, "ticker_stats", None)
    entity_id = str(getattr(opp, "entity_id", "") or "")
    alloc = getattr(engine, "allocation", None) if engine is not None else None
    win_rate = _ticker_win_rate(opp)
    suggested = _suggested_shares(engine, opp)
    min_lot = _lot_size(engine, entity_id)
    return {
        "local_id": int(getattr(opp, "local_id", 0) or 0),
        "entity_id": entity_id,
        "name": str(getattr(opp, "name", "") or ""),
        "status_tags": _status_tags(getattr(opp, "status_tags", None)),
        "entry_price": float(getattr(opp, "entry_price_raw", 0.0) or 0.0),
        "stats": _stats_dict(ticker),
        "lot_size": min_lot,
        "lot_step": _lot_step(engine, entity_id, min_lot),
        "suggested_shares": suggested,
        "suggested_cash": _suggested_cash(alloc, opp, suggested),
        "suggested_basis": _suggested_basis(alloc, win_rate=win_rate) if alloc else "",
    }


def _draft_lines(engine: Any) -> List[Dict[str, Any]]:
    draft = dict(getattr(engine, "draft", None) or {})
    lines: List[Dict[str, Any]] = []
    lookup = getattr(engine, "opportunity_by_local", None)
    for lid in sorted(draft):
        shares = int(draft[lid])
        opp = lookup(int(lid)) if callable(lookup) else None
        if opp is None:
            continue
        price = float(getattr(opp, "entry_price_raw", 0.0) or 0.0)
        notes = dict(getattr(engine, "draft_notes", None) or {})
        note = str(notes.get(int(lid), "") or "").strip()
        line = {
            "local_id": int(getattr(opp, "local_id", lid) or lid),
            "entity_id": str(getattr(opp, "entity_id", "") or ""),
            "name": str(getattr(opp, "name", "") or ""),
            "status_tags": _status_tags(getattr(opp, "status_tags", None)),
            "shares": shares,
            "entry_price": price,
            "notional": float(shares) * price,
        }
        if note:
            line["note"] = note
        lines.append(line)
    return lines


def _exit_dict(notice: Any) -> Dict[str, Any]:
    return {
        "date": str(getattr(notice, "date", "") or ""),
        "entity_id": str(getattr(notice, "entity_id", "") or ""),
        "name": str(getattr(notice, "name", "") or ""),
        "status_tags": _status_tags(getattr(notice, "status_tags", None)),
        "shares": int(getattr(notice, "shares", 0) or 0),
        "profit": float(getattr(notice, "profit", 0.0) or 0.0),
        "goal_names": str(getattr(notice, "goal_names", "") or ""),
        "reason": str(getattr(notice, "reason", "") or ""),
    }


def session_index_row(row: Dict[str, Any]) -> Dict[str, Any]:
    raw = dict(row or {})
    return {
        "dm_id": str(raw.get("dm_id") or ""),
        "status": str(raw.get("status") or ""),
        "current_date": str(raw.get("current_date") or ""),
        "updated_at": str(raw.get("updated_at") or ""),
    }


def session_list_message(payload: Dict[str, Any]) -> Dict[str, Any]:
    body = dict(payload or {})
    return {
        "version_id": str(body.get("version_id") or ""),
        "strategy_key": str(body.get("strategy_key") or ""),
        "has_portfolio": bool(body.get("has_portfolio")),
        "last_session_id": str(body.get("last_session_id") or ""),
        "has_completed": bool(body.get("has_completed")),
        "sessions": [session_index_row(row) for row in (body.get("sessions") or [])],
    }


def _calendar_action(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    side = str(raw.get("side") or "").strip().lower()
    if side not in {"buy", "sell"}:
        return None
    shares = int(raw.get("shares") or 0)
    if shares <= 0:
        return None
    item = {
        "side": side,
        "entity_id": str(raw.get("entity_id") or ""),
        "name": str(raw.get("name") or ""),
        "shares": shares,
        "amount": float(raw.get("amount") or 0.0),
    }
    note = str(raw.get("note") or "").strip()
    if side == "buy" and note:
        item["note"] = note
    return item


def _calendar_days(engine: Any) -> List[Dict[str, Any]]:
    fn = getattr(engine, "calendar_journal", None)
    if not callable(fn):
        return []
    out: List[Dict[str, Any]] = []
    try:
        rows = fn() or []
    except (TypeError, ValueError):
        return []
    for row in rows:
        if not isinstance(row, dict):
            continue
        date = str(row.get("date") or "").strip()
        if not date:
            continue
        actions = [
            item
            for item in (_calendar_action(raw) for raw in (row.get("actions") or []))
            if item is not None
        ]
        opp_count = int(row.get("opp_count") or 0)
        if opp_count <= 0 and not actions:
            continue
        out.append(
            {
                "date": date,
                "opp_count": max(opp_count, 0),
                "actions": actions,
            }
        )
    return out


def session_snapshot(
    engine: Any,
    *,
    exits: Optional[Sequence[Any]] = None,
) -> Dict[str, Any]:
    """一局现场：现金 / 机会 / 草稿。holdings 与 info 另接口，避免每次查点位价。"""
    account = getattr(engine, "account", None)
    cash = float(getattr(account, "cash", 0.0) or 0.0) if account is not None else 0.0
    initial = (
        float(getattr(account, "initial_cash", 0.0) or 0.0)
        if account is not None
        else 0.0
    )
    open_count = 0
    if account is not None and callable(getattr(account, "open_position_count", None)):
        open_count = int(account.open_position_count() or 0)
    allocation = getattr(engine, "allocation", None)
    max_size = 0
    if allocation is not None:
        max_size = int(getattr(allocation, "max_portfolio_size", 0) or 0)
    current_date = str(getattr(engine, "current_date", "") or "")
    timeline = getattr(engine, "timeline", None)
    start_date = ""
    end_date = ""
    asof = None
    if timeline is not None:
        start_date = str(getattr(timeline, "start_date", "") or "")
        end_date = str(getattr(timeline, "end_date", "") or "")
        if callable(getattr(timeline, "asof_stats", None)):
            asof = _stats_dict(timeline.asof_stats(current_date))
    draft = _draft_lines(engine)
    phase = str(getattr(engine, "phase", "") or "")
    completed = bool(getattr(engine, "is_completed", False))
    return {
        "dm_id": str(getattr(engine, "dm_id", "") or ""),
        "version_id": str(getattr(engine, "version_id", "") or ""),
        "strategy_key": str(getattr(engine, "strategy_key", "") or ""),
        "status": str(getattr(engine, "status", "") or ""),
        "phase": phase,
        "completed": completed,
        "current_date": current_date,
        "start_date": start_date,
        "end_date": end_date,
        "cash": cash,
        "initial_cash": initial,
        "open_position_count": open_count,
        "max_portfolio_size": max_size,
        "allocation_mode": _allocation_mode(allocation),
        "asof_stats": asof,
        "opportunities": [
            _opportunity_dict(opp, engine) for opp in (engine.opportunities() or [])
        ],
        "draft": draft,
        "bill": list(draft) if phase == "confirming" else [],
        "exits": [_exit_dict(item) for item in (exits or ())],
        "calendar": _calendar_days(engine),
        "report_available": completed,
    }


def _goal_item(item: Any) -> Dict[str, Any]:
    if isinstance(item, dict):
        text = str(item.get("text") or "").strip()
        return {
            "text": text,
            "kind": str(item.get("kind") or "").strip() or "other",
            "done": bool(item.get("done")),
        }
    text = str(getattr(item, "text", "") or item or "").strip()
    kind = str(getattr(item, "kind", "") or "").strip()
    done = bool(getattr(item, "done", False))
    return {"text": text, "kind": kind or "other", "done": done}


def holdings_message(engine: Any, rows: Iterable[Any]) -> Dict[str, Any]:
    holdings: List[Dict[str, Any]] = []
    for row in rows or ():
        holdings.append(
            {
                "entity_id": str(getattr(row, "entity_id", "") or ""),
                "name": str(getattr(row, "name", "") or ""),
                "status_tags": _status_tags(getattr(row, "status_tags", None)),
                "shares": int(getattr(row, "shares", 0) or 0),
                "buy_date": str(getattr(row, "buy_date", "") or ""),
                "buy_price": float(getattr(row, "buy_price", 0.0) or 0.0),
                "hold_days": int(getattr(row, "hold_days", 0) or 0),
                "hold_unit": str(getattr(row, "hold_unit", "") or "natural_day"),
                "close": getattr(row, "close", None),
                "unrealized": getattr(row, "unrealized", None),
                "roi": getattr(row, "roi", None),
                "market_value": getattr(row, "market_value", None),
                "note": str(getattr(row, "note", "") or "").strip(),
                "goals": [_goal_item(item) for item in (getattr(row, "goals", None) or [])],
            }
        )
    return {
        "dm_id": str(getattr(engine, "dm_id", "") or ""),
        "current_date": str(getattr(engine, "current_date", "") or ""),
        "holdings": holdings,
    }


def info_message(payload: Dict[str, Any]) -> Dict[str, Any]:
    """CLI 表 + 与 V2-07c 同形的 candles / indicator_series / chart_layers；NaN 收成 null。"""
    body = dict(payload or {})
    columns = [str(col) for col in (body.get("columns") or [])]
    rows = [_sanitize_row(row) for row in (body.get("rows") or [])]
    candles = [item for row in rows if (item := _candle_from_row(row)) is not None]
    layers = body.get("chart_layers")
    if not isinstance(layers, list):
        layers = []
    return {
        "entity_id": str(body.get("entity_id") or ""),
        "name": str(body.get("name") or ""),
        "status_tags": _status_tags(body.get("status_tags")),
        "as_of": str(body.get("as_of") or ""),
        "stats": _stats_dict(body.get("stats")),
        "ticker_stats": _stats_dict(body.get("ticker_stats")),
        "columns": columns,
        "rows": rows,
        "candles": candles,
        "indicator_series": _indicator_series_from_rows(columns, rows),
        "chart_layers": layers,
    }


__all__ = [
    "holdings_message",
    "info_message",
    "session_index_row",
    "session_list_message",
    "session_snapshot",
]
