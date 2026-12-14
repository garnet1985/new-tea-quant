"""describe_market / list_markets：只读市场规则摘要。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.market_rules import MarketRules


def list_markets(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """列出可用 market_id 与目录摘要。"""
    _ = arguments
    try:
        ids = list(MarketRules.available_ids())
        default_id = str(MarketRules.default_market_id() or "")
        catalog = MarketRules.list_catalog_entries()
    except Exception as exc:
        return {"ok": False, "error": f"无法列出市场: {exc}"}
    rows: List[Dict[str, Any]] = []
    if isinstance(catalog, list) and catalog:
        for item in catalog:
            if not isinstance(item, dict):
                continue
            rows.append(
                {
                    "market_id": item.get("market_id") or item.get("id") or item.get("key"),
                    "name": item.get("name") or item.get("display_name"),
                    "description": str(item.get("description") or "")[:120],
                }
            )
    else:
        rows = [{"market_id": mid, "name": mid} for mid in ids]
    return {
        "ok": True,
        "default_market_id": default_id,
        "markets": rows,
        "count": len(rows),
        "note": "策略 settings.market_id 选用这些 id；细则用 describe_market。",
    }


def describe_market(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """只读描述某市场的费用/交收/涨跌停等规则摘要。不切换进程挂载。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"market_id"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    market_id = str(args.get("market_id") or "").strip()
    try:
        mid = MarketRules.resolve_market_id(market_id) if market_id else MarketRules.default_market_id()
        rules = MarketRules.for_market(mid)
    except Exception as exc:
        return {"ok": False, "market_id": market_id, "error": f"无法加载市场规则: {exc}"}

    def _call(name: str, default: Any = None) -> Any:
        attr = getattr(rules, name, default)
        try:
            return attr() if callable(attr) else attr
        except Exception:
            return default

    fees: List[Dict[str, Any]] = []
    try:
        for fee in _call("fee_components", []) or []:
            if isinstance(fee, dict):
                fees.append(
                    {
                        "id": fee.get("id") or fee.get("key") or fee.get("name"),
                        "name": fee.get("name") or fee.get("display_name") or fee.get("description"),
                        "description": fee.get("description") or "",
                        "side": fee.get("side") or "",
                        "rate": fee.get("rate") or fee.get("ratio"),
                        "min_amount": fee.get("min_amount"),
                    }
                )
    except Exception:
        fees = []

    return {
        "ok": True,
        "market_id": _call("market_id", mid),
        "name": _call("name", ""),
        "description": str(_call("description", "") or "")[:200],
        "calendar_market_id": _call("calendar_market_id"),
        "timezone": _call("timezone"),
        "currency": _call("currency"),
        "trading_days_per_year": _call("trading_days_per_year"),
        "allow_short": _call("allow_short"),
        "sell_restriction_t_plus": _call("sell_restriction_t_plus"),
        "settlement_t_plus": _call("settlement_t_plus"),
        "allow_enter_at_limit_up": _call("allow_enter_at_limit_up"),
        "allow_exit_at_limit_down": _call("allow_exit_at_limit_down"),
        "fee_components": fees[:12],
        "detail": _market_detail(rules),
        "note": "只读摘要，未改进程挂载。策略仍以 settings.market_id 为准。",
    }


def _market_detail(rules: Any) -> Dict[str, Any]:
    """卡片要用的时段、涨跌停、手数和分层。取不到就空。"""
    raw: Dict[str, Any] = {}
    try:
        loaded = rules.raw_settings
        if isinstance(loaded, dict):
            raw = loaded
    except Exception:
        raw = {}
    meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
    session = raw.get("session") if isinstance(raw.get("session"), dict) else {}
    amplitude = raw.get("amplitude_limit") if isinstance(raw.get("amplitude_limit"), dict) else {}
    lot = raw.get("lot_size") if isinstance(raw.get("lot_size"), dict) else {}
    sampling = raw.get("sampling") if isinstance(raw.get("sampling"), dict) else {}
    return {
        "location": str(meta.get("location") or "").strip(),
        "pnl_color_rule": str(meta.get("pnl_color_rule") or "").strip(),
        "segments": [
            {"start": str(row.get("start") or ""), "end": str(row.get("end") or "")}
            for row in (session.get("segments") or [])
            if isinstance(row, dict)
        ][:6],
        "default_ratio": amplitude.get("default_ratio"),
        "amplitude_rules": _match_rules(amplitude.get("rules"), ("ratio",))[:8],
        "default_min_lot": lot.get("default_min_lot"),
        "default_lot_step": lot.get("default_lot_step"),
        "lot_rules": _match_rules(lot.get("rules"), ("min_lot", "lot_step"))[:8],
        "strata": _strata(sampling.get("strata"))[:8],
    }


def _match_rules(raw: Any, extra: tuple[str, ...]) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        matching = item.get("matching") if isinstance(item.get("matching"), dict) else {}
        row = {
            "name": str(item.get("description") or item.get("key") or "").strip(),
            "pattern": str(matching.get("id_pattern") or "").strip(),
        }
        for key in extra:
            row[key] = item.get(key)
        out.append(row)
    return out


def _strata(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        matching = item.get("matching") if isinstance(item.get("matching"), dict) else {}
        out.append(
            {
                "name": str(item.get("description") or item.get("id") or "").strip(),
                "pattern": str(matching.get("id_pattern") or "").strip(),
            }
        )
    return out
