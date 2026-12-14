"""市场规则只读目录，以及佣金这一项用户覆盖。"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from core.infra.locale import Locale
from core.infra.locale.constants import missing_message_key
from core.modules.market_rules.core.loader import (
    _read_json,
    load_market_config,
    source_label,
    userspace_markets_dir,
)
from core.modules.market_rules.core.services.effective_period import effective_on, norm_ymd


def _text(key: str, fallback: str, **parts: str) -> str:
    """当前语言的展示句。缺词条时用中文原稿，避免页面冒出 ⟪key⟫。"""
    raw = Locale.t(key)
    if raw == missing_message_key(key):
        raw = fallback
    for name, value in parts.items():
        raw = raw.replace("{" + name + "}", value)
    return raw


def _day(raw: str) -> str:
    return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"


def _period_label(item: Dict[str, Any]) -> str:
    start = norm_ymd(item.get("effective_from"))
    until = norm_ymd(item.get("effective_until"))
    if start and until:
        return _text(
            "market_rules.period.range",
            f"{_day(start)} 至 {_day(until)}",
            start=_day(start),
            end=_day(until),
        )
    if start:
        return _text("market_rules.period.from", f"{_day(start)} 起", day=_day(start))
    if until:
        return _text("market_rules.period.until", f"至 {_day(until)}", day=_day(until))
    return _text("market_rules.period.always", "一直有效")


def _ratio_label(ratio: Any) -> str:
    try:
        value = float(ratio)
    except (TypeError, ValueError):
        return "—"
    if value <= 0:
        return _text("market_rules.ratio.none", "无涨跌幅")
    pct = value * 100.0
    if abs(pct - round(pct)) < 1e-6:
        return f"±{int(round(pct))}%"
    return f"±{pct:.2f}%"


def _rate_label(rate: Any) -> str:
    try:
        value = float(rate)
    except (TypeError, ValueError):
        return "—"
    if value == 0:
        return "0"
    pct = value * 100.0
    text = f"{pct:.4f}".rstrip("0").rstrip(".")
    return f"{text}%"


_RISK_NAMES = {"st": "ST", "star_st": "*ST"}


def _risk_label(risk: Any) -> str:
    if not isinstance(risk, dict) or not risk:
        return ""
    bits = []
    for tag, cfg in risk.items():
        ratio = cfg.get("ratio") if isinstance(cfg, dict) else cfg
        name = _RISK_NAMES.get(str(tag), str(tag))
        bits.append(f"{name} {_ratio_label(ratio)}")
    return _text("market_rules.risk.sep", "、").join(bits)


def _side_label(side: str) -> str:
    key = str(side or "").strip().lower()
    if key == "buy":
        return _text("market_rules.side.buy", "买入")
    if key == "sell":
        return _text("market_rules.side.sell", "卖出")
    return _text("market_rules.side.both", "买卖")


def _rule_text(market_id: str, kind: str, key: str, source: str) -> str:
    token = str(key or "").strip()
    if not token:
        return source
    return _text(f"market_rules.copy.{market_id}.{kind}.{token}", source)


def describe_market(market_id: str) -> Dict[str, Any]:
    """合并后的一份市场规则，供高级功能页展示。"""
    mid = str(market_id or "").strip()
    cfg = load_market_config(mid)
    meta = cfg.get("meta") if isinstance(cfg.get("meta"), dict) else {}
    trading = cfg.get("trading") if isinstance(cfg.get("trading"), dict) else {}
    amplitude = cfg.get("amplitude_limit") if isinstance(cfg.get("amplitude_limit"), dict) else {}
    lot = cfg.get("lot_size") if isinstance(cfg.get("lot_size"), dict) else {}
    costs = cfg.get("costs") if isinstance(cfg.get("costs"), dict) else {}
    fees_raw = costs.get("fee_components") if isinstance(costs.get("fee_components"), list) else []
    lot_map = {}
    maps = cfg.get("instrument_maps") if isinstance(cfg.get("instrument_maps"), dict) else {}
    if isinstance(maps.get("lot"), dict):
        lot_map = maps["lot"]

    rules: List[Dict[str, Any]] = []
    for item in amplitude.get("rules") or []:
        if not isinstance(item, dict):
            continue
        rule_key = str(item.get("key") or "")
        rules.append(
            {
                "key": rule_key,
                "description": _rule_text(mid, "amplitude", rule_key, str(item.get("description") or "")),
                "ratio_label": _ratio_label(item.get("ratio")),
                "risk_label": _risk_label(item.get("risk")),
                "period_label": _period_label(item),
            }
        )

    lot_rules: List[Dict[str, Any]] = []
    for item in lot.get("rules") or []:
        if not isinstance(item, dict):
            continue
        rule_key = str(item.get("key") or "")
        lot_rules.append(
            {
                "key": rule_key,
                "description": _rule_text(mid, "lot", rule_key, str(item.get("description") or "")),
                "min_lot": item.get("min_lot"),
                "lot_step": item.get("lot_step"),
                "period_label": _period_label(item),
            }
        )

    fees: List[Dict[str, Any]] = []
    commission_rate = 0.0
    commission_min = 0.0
    for item in fees_raw:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "")
        current = effective_on(item, "")
        editable = key == "commission" and current
        rate = float(item.get("rate") or 0.0)
        min_amount = item.get("min_amount")
        if editable:
            commission_rate = rate
            commission_min = float(min_amount or 0.0)
        fees.append(
            {
                "key": key,
                "description": _rule_text(mid, "fee", key, str(item.get("description") or "")),
                "side_label": _side_label(str(item.get("side") or "")),
                "rate": rate,
                "rate_label": _rate_label(rate),
                "min_amount": min_amount,
                "period_label": _period_label(item),
                "editable": editable,
            }
        )

    bands = amplitude.get("bands") if isinstance(amplitude.get("bands"), list) else []
    return {
        "market_id": mid,
        "name": _text(f"market_rules.label.{mid}", str(meta.get("name") or mid)),
        "description": _text(f"market_rules.copy.{mid}.summary", str(meta.get("description") or "")),
        "currency": str(meta.get("currency") or ""),
        "calendar": str(meta.get("calendar") or ""),
        "source": source_label(mid),
        "trading": {
            "sell_restriction_t_plus": trading.get("sell_restriction_t_plus"),
            "settlement_t_plus": trading.get("settlement_t_plus"),
            "allow_short": bool(trading.get("allow_short")),
        },
        "amplitude": {
            "mode": str(amplitude.get("mode") or "ratio"),
            "default_label": _ratio_label(amplitude.get("default_ratio")),
            "default_risk_label": _risk_label(amplitude.get("default_risk")),
            "rules": rules,
            "bands": [
                {
                    "max_price": row.get("max_price"),
                    "limit": row.get("limit"),
                }
                for row in bands
                if isinstance(row, dict)
            ],
        },
        "lot": {
            "default_min_lot": lot.get("default_min_lot"),
            "default_lot_step": lot.get("default_lot_step"),
            "source": str(lot_map.get("source") or "rules_only"),
            "rules": lot_rules,
        },
        "fees": fees,
        "commission": {
            "rate": commission_rate,
            "min_amount": commission_min,
        },
    }


_MARKET_ORDER = {
    "china_a_stock": 0,
    "hong_kong": 1,
    "us_stock": 2,
}


def list_market_catalog() -> List[Dict[str, Any]]:
    from core.modules.market_rules.core.loader import discover_market_ids

    out: List[Dict[str, Any]] = []
    for mid in discover_market_ids():
        try:
            out.append(describe_market(mid))
        except ValueError:
            continue
    out.sort(key=lambda row: (_MARKET_ORDER.get(row["market_id"], 100), row["name"]))
    return out


def save_commission_override(
    market_id: str,
    *,
    rate: float,
    min_amount: float,
) -> Dict[str, Any]:
    """只改 userspace 里这一市场的佣金，不改幅度和税率。"""
    try:
        rate_f = float(rate)
        min_f = float(min_amount)
    except (TypeError, ValueError) as exc:
        raise ValueError("佣金率和最低佣金须为数字") from exc
    if rate_f < 0 or rate_f > 0.05:
        raise ValueError("佣金率须在 0 到 0.05 之间")
    if min_f < 0 or min_f > 100000:
        raise ValueError("最低佣金须在 0 到 100000 之间")

    mid = str(market_id or "").strip()
    load_market_config(mid)
    user_dir = userspace_markets_dir()
    if user_dir is None:
        raise ValueError("用户配置目录不可用")
    user_dir.mkdir(parents=True, exist_ok=True)
    path = user_dir / f"{mid}.json"
    existing: Dict[str, Any] = _read_json(path) or {}
    costs = existing.get("costs") if isinstance(existing.get("costs"), dict) else {}
    fees = costs.get("fee_components") if isinstance(costs.get("fee_components"), list) else []
    next_fees: List[Any] = []
    found = False
    for item in fees:
        if isinstance(item, dict) and str(item.get("key") or "") == "commission":
            row = dict(item)
            row["rate"] = rate_f
            row["min_amount"] = min_f
            row.setdefault("side", "both")
            row.setdefault("charge", "dynamic")
            row.setdefault("is_tax", False)
            next_fees.append(row)
            found = True
        else:
            next_fees.append(item)
    if not found:
        next_fees.append(
            {
                "key": "commission",
                "description": "券商佣金，买卖双边",
                "side": "both",
                "charge": "dynamic",
                "rate": rate_f,
                "min_amount": min_f,
                "is_tax": False,
            }
        )
    existing["costs"] = {**costs, "fee_components": next_fees}
    path.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _remount_if_current(mid)
    return describe_market(mid)


def _remount_if_current(market_id: str) -> None:
    from core.modules.market_rules.market_rules import MarketRules

    try:
        current = MarketRules.current().market_id
    except RuntimeError:
        return
    if current == market_id:
        MarketRules.mount(market_id)


__all__ = ["describe_market", "list_market_catalog", "save_commission_override"]
