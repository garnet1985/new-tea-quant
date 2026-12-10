"""问题解析：一轮一个语气，按用户顺序给出粗 action。

不拆 work 的做法。未知 action 收成 unknown。
gap 不由模型给出，由本地缺口表覆盖。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

# confirm 非 root intent；仍列入以便解析后由 router 改写（模型误标兜底）
PLAN_ACTIONS = frozenset(
    {
        "identity",
        "redline",
        "advice",
        "explain",
        "search",
        "work",
        "resume",
        "feedback",
        "chat",
        "confirm",
        "unknown",
    }
)
PLAN_TONES = frozenset(
    {"neutral", "impatient", "frustrated", "polite", "novice"}
)
PLAN_ITEM_LIMIT = 8
PLAN_TEXT_MAX = 240


@dataclass(frozen=True)
class PlanItem:
    """用户顺序中的一问。``text`` 是原句切片，可空。

    ``continues`` 为真表示这问顺着上一轮，沿用当前任务，不另开一件。
    """

    i: int
    action: str
    text: str
    continues: bool = False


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
        if action in {"general_chat", "general-chat", "chitchat"}:
            action = "chat"
        # 旧名 / 模型偶发：out_of_scope → unknown（听不懂，不是闲聊）
        if action == "out_of_scope":
            action = "unknown"
        if action not in PLAN_ACTIONS:
            action = "unknown"
        text = str(item.get("text") or "").strip()
        if len(text) > PLAN_TEXT_MAX:
            text = text[:PLAN_TEXT_MAX]
        order = _item_index(item.get("i"), fallback=index + 1)
        staged.append(
            (
                order,
                index,
                PlanItem(
                    i=order,
                    action=action,
                    text=text,
                    continues=_flag(item.get("continues")),
                ),
            )
        )
    staged.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in staged[:PLAN_ITEM_LIMIT]]


def _flag(raw: object) -> bool:
    if isinstance(raw, bool):
        return raw
    return str(raw or "").strip().lower() in {"1", "true", "yes"}


def _item_index(raw: Any, *, fallback: int) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return fallback
    return value if value > 0 else fallback
