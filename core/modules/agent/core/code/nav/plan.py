"""问题解析：一轮一个语气，按用户顺序给出粗 action。

不拆 work 的做法，也不在这里改执行管道。未知 action 收成 explain。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

PLAN_ACTIONS = frozenset(
    {"identity", "advice", "explain", "work", "feedback", "gap", "confirm"}
)
PLAN_TONES = frozenset(
    {"neutral", "impatient", "frustrated", "polite", "novice"}
)
PLAN_ITEM_LIMIT = 8
PLAN_TEXT_MAX = 240


@dataclass(frozen=True)
class PlanItem:
    """用户顺序中的一问。``text`` 是原句切片，可空。"""

    i: int
    action: str
    text: str


@dataclass(frozen=True)
class TurnPlan:
    tone: str
    items: Tuple[PlanItem, ...]


def parse_turn_plan(reply: str) -> Optional[TurnPlan]:
    """解析模型的计划 JSON。格式不对或没有条目时返回 None。"""
    payload = _extract_object(reply)
    if payload is None:
        return None
    items = _normalize_items(payload.get("items"))
    if not items:
        return None
    return TurnPlan(tone=_normalize_tone(payload.get("tone")), items=tuple(items))


def _extract_object(reply: str) -> Optional[dict]:
    body = str(reply or "").strip()
    if body.startswith("```"):
        body = re.sub(r"^```(?:json)?\s*", "", body)
        body = re.sub(r"\s*```$", "", body).strip()
    start = body.find("{")
    if start < 0:
        return None
    try:
        payload, _end = json.JSONDecoder().raw_decode(body[start:])
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _normalize_tone(raw: object) -> str:
    key = str(raw or "").strip().lower()
    return key if key in PLAN_TONES else "neutral"


def _normalize_items(raw: object) -> List[PlanItem]:
    if not isinstance(raw, list):
        return []
    staged: List[Tuple[int, int, PlanItem]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue
        action = str(item.get("action") or "").strip()
        if action not in PLAN_ACTIONS:
            action = "explain"
        text = str(item.get("text") or "").strip()
        if len(text) > PLAN_TEXT_MAX:
            text = text[:PLAN_TEXT_MAX]
        order = _item_index(item.get("i"), fallback=index + 1)
        staged.append((order, index, PlanItem(i=order, action=action, text=text)))
    staged.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in staged[:PLAN_ITEM_LIMIT]]


def _item_index(raw: Any, *, fallback: int) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return fallback
    return value if value > 0 else fallback
