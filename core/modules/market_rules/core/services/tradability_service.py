#!/usr/bin/env python3
"""可交易性 / 时段命中（停牌、IPO 窗口等）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple


@dataclass(frozen=True)
class TradableGate:
    """tradable 规则门闸。"""

    allow_enter: bool = True
    allow_exit: bool = True
    tag_id: str = ""


def _norm_ymd(value: Any) -> str:
    raw = str(value or "").strip().replace("-", "").replace("/", "")
    if len(raw) != 8 or not raw.isdigit():
        return ""
    return raw


def parse_period_map(raw: Any) -> Dict[str, List[Tuple[str, str]]]:
    """``{stock_id: [[start,end], ...]}`` → 规范化区间表。"""
    out: Dict[str, List[Tuple[str, str]]] = {}
    if not isinstance(raw, dict):
        return out
    for sid, periods in raw.items():
        key = str(sid or "").strip()
        if not key or not isinstance(periods, list):
            continue
        rows: List[Tuple[str, str]] = []
        for item in periods:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                a, b = _norm_ymd(item[0]), _norm_ymd(item[1])
            elif isinstance(item, dict):
                a = _norm_ymd(item.get("start") or item.get("from"))
                b = _norm_ymd(item.get("end") or item.get("to"))
            else:
                continue
            if a and b and a <= b:
                rows.append((a, b))
        if rows:
            out[key] = rows
    return out


def date_in_periods(date: str, periods: Sequence[Tuple[str, str]]) -> bool:
    d = _norm_ymd(date)
    if not d:
        return False
    for start, end in periods:
        if start <= d <= end:
            return True
    return False


class TradabilityService:
    """解析 risk_tags 中的 tradable / 时段规则。"""

    @staticmethod
    def parse_tags(tags: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for tag in tags or []:
            if not isinstance(tag, dict):
                continue
            tid = str(tag.get("id") or tag.get("key") or "").strip()
            if not tid:
                continue
            rules = tag.get("rules") if isinstance(tag.get("rules"), list) else []
            demo = parse_period_map(tag.get("demo_periods") or tag.get("periods"))
            matching = tag.get("matching") if isinstance(tag.get("matching"), dict) else {}
            data_key = str(matching.get("data_key") or "").strip()
            match_on = str(matching.get("match_on") or "").strip().lower()
            out.append(
                {
                    "id": tid,
                    "rules": [dict(r) for r in rules if isinstance(r, dict)],
                    "demo_periods": demo,
                    "data_key": data_key,
                    "match_on": match_on,
                }
            )
        return out

    @staticmethod
    def active_tag_ids(
        stock_id: str,
        date: str,
        parsed_tags: Sequence[Mapping[str, Any]],
        *,
        period_provider: Any = None,
    ) -> List[str]:
        """命中 data_period / demo_periods 的 tag id 列表。"""
        sid = str(stock_id or "").strip()
        d = _norm_ymd(date)
        hit: List[str] = []
        if not sid or not d:
            return hit
        for tag in parsed_tags:
            tid = str(tag.get("id") or "").strip()
            if not tid:
                continue
            demo = tag.get("demo_periods") or {}
            periods = demo.get(sid) if isinstance(demo, dict) else None
            if periods and date_in_periods(d, periods):
                hit.append(tid)
                continue
            if str(tag.get("match_on") or "") == "data_period" and period_provider is not None:
                data_key = str(tag.get("data_key") or "").strip()
                try:
                    raw = period_provider(sid, d, data_key, tid)
                except Exception:
                    raw = None
                if raw is True:
                    hit.append(tid)
                elif isinstance(raw, (list, tuple)) and date_in_periods(d, parse_period_map({sid: list(raw)}).get(sid, [])):
                    hit.append(tid)
        return hit

    @staticmethod
    def resolve_tradable_gate(
        active_tag_ids: Sequence[str],
        parsed_tags: Sequence[Mapping[str, Any]],
    ) -> TradableGate:
        """多个 tradable 规则取最严（任一禁止则禁止）。"""
        allow_enter = True
        allow_exit = True
        tag_id = ""
        active = {str(x) for x in active_tag_ids}
        for tag in parsed_tags:
            tid = str(tag.get("id") or "").strip()
            if tid not in active:
                continue
            for rule in tag.get("rules") or []:
                if str(rule.get("type") or "").strip().lower() != "tradable":
                    continue
                if "allow_enter" in rule:
                    allow_enter = allow_enter and bool(rule.get("allow_enter"))
                if "allow_exit" in rule:
                    allow_exit = allow_exit and bool(rule.get("allow_exit"))
                tag_id = tid or tag_id
        return TradableGate(allow_enter=allow_enter, allow_exit=allow_exit, tag_id=tag_id)

    @staticmethod
    def amplitude_ratio_override(
        active_tag_ids: Sequence[str],
        parsed_tags: Sequence[Mapping[str, Any]],
    ) -> Optional[float]:
        """risk_tags 中 type=amplitude 的 ratio 覆盖（后扫覆盖）。"""
        active = {str(x) for x in active_tag_ids}
        override: Optional[float] = None
        for tag in parsed_tags:
            tid = str(tag.get("id") or "").strip()
            if tid not in active:
                continue
            for rule in tag.get("rules") or []:
                if str(rule.get("type") or "").strip().lower() != "amplitude":
                    continue
                if "ratio" not in rule:
                    continue
                try:
                    override = float(rule.get("ratio"))
                except (TypeError, ValueError):
                    continue
        return override


__all__ = [
    "TradabilityService",
    "TradableGate",
    "parse_period_map",
    "date_in_periods",
]
