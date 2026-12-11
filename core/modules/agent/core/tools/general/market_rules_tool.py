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
                        "id": fee.get("id") or fee.get("name"),
                        "name": fee.get("name") or fee.get("display_name"),
                        "rate": fee.get("rate") or fee.get("ratio"),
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
        "note": "只读摘要，未改进程挂载。策略仍以 settings.market_id 为准。",
    }
