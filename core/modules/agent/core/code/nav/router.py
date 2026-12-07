"""Navigator：意图 → 有序处理清单。补全打当前 Provider（由调用方传入）。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from core.modules.agent.core.code.conf.conf import NAVIGATOR_MODE_ENV
from core.modules.agent.core.code.executor.guider.patterns import is_architecture_question
from core.modules.agent.core.code.nav import patterns as P
from core.modules.agent.core.code.nav.classifier import classify_route, sort_pipeline
from core.modules.agent.core.code.nav.plan import PlanItem, TurnPlan


@dataclass(frozen=True)
class Route:
    """``plan`` 为粗 action（用户顺序）。``queue`` 是投影后的旧 kind，评测仍读它。"""

    kind: str
    queue: Tuple[str, ...] = field(default_factory=tuple)
    tone: str = "neutral"
    plan: Tuple[PlanItem, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.queue:
            object.__setattr__(self, "queue", (self.kind,))


def route(
    text: str,
    *,
    provider_id: str,
    mode: Optional[str] = None,
    billing: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
) -> Route:
    """``provider_id`` 必须是本次锁定的唯一 Provider。"""
    raw = str(text or "").strip()
    if not raw:
        return Route("guide")

    key = (mode or _mode_from_env()).strip().lower()
    if key == "regex":
        return regex_route(raw)

    pid = str(provider_id or "").strip()
    if not pid:
        return regex_route(raw)

    memory_block = ""
    sid = str(session_id or "").strip()
    if sid:
        from core.modules.agent.core.code.memory.dialogue_memory import (
            dialogue_projection,
        )

        memory_block = dialogue_projection(sid)
    plan = classify_route(
        raw, provider_id=pid, billing=billing, memory_block=memory_block
    )
    if plan is not None:
        # 语意分流为准：模型已给出计划时不再用正则改写 action。
        # 正则仅作 classify 失败时的弱兜底（见下方 regex_route）。
        return route_from_plan(plan, raw)
    return regex_route(raw)


def regex_route(text: str) -> Route:
    """弱兜底：仅 ``mode=regex``、无 provider、或 classifier 失败时使用。"""
    raw = str(text or "").strip()
    if not raw:
        return Route("guide")
    return route_from_kinds(_detect_regex_kinds(raw))


def route_from_kinds(kinds: List[str]) -> Route:
    """正则兜底：仍按旧 rank 排成现有单管道 kind。"""
    ordered = sort_pipeline(kinds) or ["guide"]
    return Route(kind=ordered[0], queue=tuple(ordered))


def route_from_plan(plan: TurnPlan, text: str = "") -> Route:
    """模型计划按用户顺序投影到现有单管道。不重排。"""
    single = len(plan.items) == 1
    kinds = [_project_action(item, text, single=single) for item in plan.items]
    if not kinds:
        kinds = ["guide"]
    return Route(
        kind=kinds[0],
        queue=tuple(kinds),
        tone=plan.tone,
        plan=plan.items,
    )


def _project_action(item: PlanItem, text: str, *, single: bool) -> str:
    """粗 action → 今天仍在跑的 kind。分管道接上之前，feedback/confirm 先走 guide。"""
    action = item.action
    if action == "identity":
        return "identity"
    if action == "advice":
        return "advice"
    if action == "work":
        return "worker"
    if action == "gap":
        return "out_of_scope"
    if action == "explain":
        probe = item.text or (text if single else "")
        if is_architecture_question(probe):
            return "guide_arch"
        return "guide"
    return "guide"


def _detect_regex_kinds(raw: str) -> List[str]:
    found: List[str] = []
    if P.is_investment_advice_trap(raw):
        found.append("advice")
    if P.is_spot_quote_question(raw):
        found.append("guide")
    if P.is_strategy_ideas_question(raw) or P.is_web_knowledge_question(raw):
        if "guide" not in found:
            found.append("guide")
    if is_architecture_question(raw):
        found.append("guide_arch")
    if P.is_product_identity_question(raw):
        found.append("identity")
    if P.force_worker(raw):
        found.append("worker")
    if not found:
        found.append("guide")
    return found


def _mode_from_env() -> str:
    raw = os.environ.get(NAVIGATOR_MODE_ENV, "").strip().lower()
    if raw == "regex":
        return "regex"
    return "model"
