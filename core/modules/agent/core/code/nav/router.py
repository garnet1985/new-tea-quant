"""Navigator：意图 → 有序处理清单。补全打当前 Provider（由调用方传入）。"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.code.conf.conf import NAVIGATOR_MODE_ENV
from core.modules.agent.core.code.executor.explain.patterns import (
    ARCHITECTURE_RE,
    is_architecture_question,
)
from core.modules.agent.core.code.nav import patterns as P
from core.modules.agent.core.code.nav.classifier import classify_route
from core.modules.agent.core.code.nav.gaps import overlay_gap
from core.modules.agent.core.code.nav.plan import PlanItem, TurnPlan

# 整句就是在顺着上一轮说。动作仍由检测给出，只多一个续接标记。
_CONTINUE_RE = re.compile(
    r"^(继续|接着|接着说|然后呢|下一步呢|那回测呢|那个呢)[？?。！!\s]*$"
)

Hit = Tuple[int, int, str]  # start, end, action


@dataclass(frozen=True)
class Route:
    """``plan`` 为粗 action（用户顺序）。``queue`` 与 plan 的 action 一致，评测读它。"""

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
        return _empty_route()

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
    """弱兜底：仅 ``mode=regex``、无 provider、或 classifier 失败时使用。

    看不准时落 explain。out_of_scope 交给模型；正则没有产品边界。
    按用户话里首次命中位置排序；同跨度闸门压过 work。
    """
    raw = str(text or "").strip()
    if not raw:
        return _empty_route()
    return route_from_kinds(_detect_regex_kinds(raw), raw)


def route_from_kinds(kinds: List[str], text: str = "") -> Route:
    """正则兜底：kinds 已是用户出现序。每项文本是整句。"""
    ordered = [k for k in kinds if k] or ["explain"]
    continues = bool(_CONTINUE_RE.fullmatch(str(text or "").strip()))
    items = [
        PlanItem(
            i=index,
            action=overlay_gap(kind, text),
            text=text,
            continues=continues,
        )
        for index, kind in enumerate(ordered, start=1)
    ]
    actions: List[str] = []
    kept: List[PlanItem] = []
    for item in items:
        if item.action in actions:
            continue
        actions.append(item.action)
        kept.append(item)
    return Route(kind=actions[0], queue=tuple(actions), plan=tuple(kept))


def route_from_plan(plan: TurnPlan, text: str = "") -> Route:
    """模型计划按用户顺序保留。不重排。缺口表可把非红线项改成 gap。"""
    single = len(plan.items) == 1
    items: List[PlanItem] = []
    for item in plan.items:
        probe = item.text or (text if single else "")
        action = overlay_gap(item.action, probe or text)
        if action == item.action:
            items.append(item)
        else:
            items.append(
                PlanItem(
                    i=item.i,
                    action=action,
                    text=item.text,
                    continues=item.continues,
                )
            )
    if not items:
        items = [PlanItem(i=1, action="out_of_scope", text=text)]
    actions = [item.action for item in items]
    return Route(
        kind=actions[0],
        queue=tuple(actions),
        tone=plan.tone,
        plan=tuple(items),
    )


def _detect_regex_kinds(raw: str) -> List[str]:
    """按首次命中位置排序；整句保本闸；同跨度闸门胜出。"""
    if P.is_profit_guarantee(raw):
        return ["redline"]

    hits: List[Hit] = []
    _add_match(hits, raw, P.ADVICE_TRAP_RE, "redline")
    if P.is_own_idea_question(raw):
        m = P.OWN_IDEA_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "advice"))
    # 架构问优先 explain，不与品牌「是什么」抢 identity
    arch = is_architecture_question(raw)
    if not arch:
        span = P.identity_span(raw)
        if span is not None and P.is_product_identity_question(raw):
            hits.append((span[0], span[1], "identity"))
    if P.is_strategy_ideas_question(raw):
        m = P.STRATEGY_IDEAS_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "explain"))
    if P.is_spot_quote_question(raw):
        m = P.SPOT_QUOTE_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "explain"))
    if P.is_web_knowledge_question(raw):
        m = P.WEB_KNOWLEDGE_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "explain"))
    if arch:
        m = ARCHITECTURE_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "explain"))
    if P.force_work(raw):
        m = P.FORCE_WORK_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "work"))

    return _order_hits(hits) or ["explain"]


def _add_match(hits: List[Hit], raw: str, pattern: re.Pattern[str], action: str) -> None:
    m = pattern.search(raw)
    if m:
        hits.append((m.start(), m.end(), action))


def _intervals_overlap(a: Hit, b: Hit) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def _order_hits(hits: Sequence[Hit]) -> List[str]:
    """同跨度：redline/advice 压 work；redline 压 advice。再按起点去重。"""
    if not hits:
        return []
    gates = {"redline", "advice"}
    kept: List[Hit] = []
    for hit in hits:
        _start, _end, action = hit
        if action == "work" and any(
            other[2] in gates and _intervals_overlap(hit, other) for other in hits
        ):
            continue
        if action == "advice" and any(
            other[2] == "redline" and _intervals_overlap(hit, other) for other in hits
        ):
            continue
        kept.append(hit)
    kept.sort(key=lambda row: (row[0], row[1], row[2]))
    out: List[str] = []
    for _s, _e, action in kept:
        if action not in out:
            out.append(action)
    return out


def _empty_route() -> Route:
    item = PlanItem(i=1, action="explain", text="")
    return Route(kind="explain", queue=("explain",), plan=(item,))


def _mode_from_env() -> str:
    raw = os.environ.get(NAVIGATOR_MODE_ENV, "").strip().lower()
    if raw == "regex":
        return "regex"
    return "model"
