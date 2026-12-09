"""Navigator：意图 → 有序处理清单。补全打当前 Provider（由调用方传入）。"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.code.policy.conf import NAVIGATOR_MODE_ENV
from core.modules.agent.core.code.executor.explain.patterns import (
    ARCHITECTURE_RE,
    is_architecture_question,
)
from core.modules.agent.core.code.nav import patterns as P
from core.modules.agent.core.code.nav.classifier import classify_route
from core.modules.agent.core.code.nav.gaps import overlay_gap
from core.modules.agent.core.code.nav.plan import PlanItem, TurnPlan

# 整句续接标记（旧 continues 旗）；「继续」类已优先落 resume intent。
_CONTINUE_RE = re.compile(
    r"^("
    r"继续|接着|接着说|然后呢|下一步呢|那回测呢|那个呢|"
    r"执行|开跑|开干|开始|确认|可以|好的|没问题|测试吧|测吧|"
    r"确认[，,]\s*开始|好的[，,]\s*开始|"
    r"重新跑|再跑一次|重跑"
    r")[？?。！!\s]*$"
)
# 纯续跑口令 → resume（弱兜底；主路径靠 classifier）
_RESUME_RE = re.compile(
    r"^("
    r"继续|接着|接着说|接着做|然后呢|下一步呢|那个呢|"
    r"继续上一步|继续刚才|继续之前|接着上一步|往下|"
    r"下一步"
    r")[？?。！!\s]*$"
)

Hit = Tuple[int, int, str]  # start, end, action


@dataclass(frozen=True)
class Route:
    """``plan`` 为粗 action（用户顺序）。``queue`` 与 plan 的 action 一致，评测读它。"""

    kind: str
    queue: Tuple[str, ...] = field(default_factory=tuple)
    tone: str = "neutral"
    plan: Tuple[PlanItem, ...] = field(default_factory=tuple)
    flags: Tuple[str, ...] = field(default_factory=tuple)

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
        decision = _empty_route()
        note_route(billing, decision, source="empty")
        return decision

    sid = str(session_id or "").strip()
    key = (mode or _mode_from_env()).strip().lower()
    if key == "regex":
        # 正则弱兜底也要吃 pending / 短句执行 overlay（否则探针与只读 ideate 对不上）
        decision = _overlay_go_now(regex_route(raw), raw, session_id=sid)
        note_route(billing, decision, source="regex")
        return decision

    pid = str(provider_id or "").strip()
    if not pid:
        decision = _overlay_go_now(regex_route(raw), raw, session_id=sid)
        note_route(billing, decision, source="regex")
        return decision

    memory_block = _nav_memory_block(sid)
    plan = classify_route(
        raw, provider_id=pid, billing=billing, memory_block=memory_block
    )
    if plan is not None:
        # 语意分流为准；短句执行 / 有待确认时硬补 work+continues。
        decision = _overlay_go_now(route_from_plan(plan, raw), raw, session_id=sid)
        note_route(billing, decision, source="model")
        return decision
    decision = _overlay_go_now(regex_route(raw), raw, session_id=sid)
    note_route(billing, decision, source="regex")
    return decision


def _nav_memory_block(session_id: str) -> str:
    """分流器要看到任务/待确认，否则「执行」会被当成听不懂。"""
    sid = str(session_id or "").strip()
    if not sid:
        return ""
    parts: List[str] = []
    try:
        from core.modules.agent.core.code.infra.memory.dialogue_memory import (
            dialogue_projection,
        )
        from core.modules.agent.core.code.infra.memory.task_memory import task_projection

        for block in (dialogue_projection(sid), task_projection(sid)):
            text = str(block or "").strip()
            if text:
                parts.append(text)
    except Exception:
        return ""
    return "\n\n".join(parts)


def _is_resume_utterance(text: str) -> bool:
    return bool(_RESUME_RE.fullmatch(str(text or "").strip()))


def _overlay_go_now(
    decision: Route, text: str, *, session_id: str = ""
) -> Route:
    """短句「执行」禁止落 unknown/chat；有待确认时默认开干（不靠堆口令正则）。

    「继续 / 继续上一步」优先 resume，不抢成 work。
    """
    from core.modules.agent.core.code.executor.worker.work_lanes import (
        is_go_now,
        is_plan_confirm_utterance,
    )

    raw = str(text or "").strip()
    # 纯续跑：不要被 pending 默认确认打成 work
    if _is_resume_utterance(raw) and not is_plan_confirm_utterance(raw):
        flags = tuple(dict.fromkeys([*(decision.flags or ()), "resume_overlay"]))
        return Route(
            kind="resume",
            queue=("resume",),
            tone=decision.tone or "neutral",
            plan=(PlanItem(i=1, action="resume", text=raw, continues=True),),
            flags=flags,
        )
    pending = ""
    sid = str(session_id or "").strip()
    if sid:
        try:
            from core.modules.agent.core.code.infra.memory.task_memory import get_task

            task = get_task(sid)
            pending = str((task or {}).get("pending") or "")
        except Exception:
            pending = ""
    short = is_plan_confirm_utterance(raw)
    loose = is_go_now(raw, pending=pending, loose=True)
    if not short and not loose:
        return decision
    kind = str(decision.kind or "")

    def _with_continues(route: Route, *extra_flags: str) -> Route:
        items = tuple(
            PlanItem(
                i=p.i,
                action=p.action,
                text=p.text or raw,
                continues=True if p.action == "work" else p.continues,
            )
            for p in (route.plan or ())
        )
        if not items:
            items = (PlanItem(i=1, action="work", text=raw, continues=True),)
        flags = tuple(dict.fromkeys([*(route.flags or ()), *extra_flags]))
        return Route(
            kind=route.kind,
            queue=route.queue or ("work",),
            tone=route.tone,
            plan=items,
            flags=flags,
        )

    # 整句就是确认口令：一律 work+continues
    if short:
        flags = tuple(dict.fromkeys([*(decision.flags or ()), "go_now_overlay"]))
        return Route(
            kind="work",
            queue=("work",),
            tone=decision.tone or "neutral",
            plan=(PlanItem(i=1, action="work", text=raw, continues=True),),
            flags=flags,
        )

    # 长句开干：救 unknown/chat，以及「单段 explain/advice」误箱；
    # 勿拆 explain→work 多段队列（金标：新闻问句 + 重跑）。
    queue = tuple(decision.queue or ())
    if kind in {"unknown", "chat"} or (
        kind in {"explain", "advice", "identity"} and queue in ((), (kind,))
    ):
        flags = tuple(dict.fromkeys([*(decision.flags or ()), "go_now_overlay"]))
        return Route(
            kind="work",
            queue=("work",),
            tone=decision.tone or "neutral",
            plan=(PlanItem(i=1, action="work", text=raw, continues=True),),
            flags=flags,
        )
    if kind == "work" or "work" in queue:
        return _with_continues(decision, "go_now_continues")
    return decision


def regex_route(text: str) -> Route:
    """弱兜底：仅 ``mode=regex``、无 provider、或 classifier 失败时使用。

    看不准时落 explain。unknown / chat 交给模型；正则没有产品边界。
    按用户话里首次命中位置排序；同跨度闸门压过 work。
    """
    raw = str(text or "").strip()
    if not raw:
        return _empty_route()
    from core.modules.agent.core.code.executor.worker.work_lanes import (
        is_plan_confirm_utterance,
    )

    if _is_resume_utterance(raw) and not is_plan_confirm_utterance(raw):
        return Route(
            kind="resume",
            queue=("resume",),
            plan=(PlanItem(i=1, action="resume", text=raw, continues=True),),
            flags=("resume_regex",),
        )
    # 「执行」整句：正则默认会落到 explain，这里直接 work+continues
    if is_plan_confirm_utterance(raw):
        return Route(
            kind="work",
            queue=("work",),
            plan=(PlanItem(i=1, action="work", text=raw, continues=True),),
            flags=("go_now_regex",),
        )
    return route_from_kinds(_detect_regex_kinds(raw), raw)


def note_route(
    billing: Optional[Dict[str, Any]],
    decision: Route,
    *,
    source: str,
) -> None:
    """C5：把分流结果写入 billing，进 llm_trace 便于抓错分流。"""
    if billing is None:
        return
    flag_map: Dict[str, Any] = {}
    for name in decision.flags or ():
        key = str(name or "").strip()
        if key:
            flag_map[key] = True
    prior = billing.get("_route_flags")
    if isinstance(prior, dict):
        flag_map = {**prior, **flag_map}
    entry: Dict[str, Any] = {
        "kind": str(decision.kind or ""),
        "queue": list(decision.queue or ()),
        "tone": str(decision.tone or "neutral"),
        "source": str(source or ""),
    }
    if flag_map:
        entry["flags"] = flag_map
        billing["_route_flags"] = flag_map
    billing["_route"] = entry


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
    """模型计划按用户顺序保留。不重排。缺口表可把非红线项改成 gap。

    语意计划为准：不按正则改写 identity/chat/work。
    仅：旧名 out_of_scope→unknown；误标 confirm→改写（confirm 非 root）；缺口表 overlay。
    """
    single = len(plan.items) == 1
    items: List[PlanItem] = []
    flags: List[str] = []
    for item in plan.items:
        probe = item.text or (text if single else "")
        action = str(item.action or "")
        if action == "out_of_scope":
            action = "unknown"
        if action == "confirm":
            flags.append("confirm_remapped")
            action = _remap_confirm_action(probe or text)
        probe_text = probe or text
        action = overlay_gap(action, probe_text)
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
        items = [PlanItem(i=1, action="unknown", text=text)]
    actions = [item.action for item in items]
    # 去重 flags 保序
    seen_f: set[str] = set()
    uniq_flags: List[str] = []
    for name in flags:
        if name in seen_f:
            continue
        seen_f.add(name)
        uniq_flags.append(name)
    return Route(
        kind=actions[0],
        queue=tuple(actions),
        tone=plan.tone,
        plan=tuple(items),
        flags=tuple(uniq_flags),
    )


def _remap_confirm_action(text: str) -> str:
    """confirm 非 root：误标时改写。动手→work，找答案→search，说明书→explain，闲聊→chat，续跑→resume。"""
    raw = str(text or "").strip()
    if not raw:
        return "unknown"
    if _is_resume_utterance(raw):
        return "resume"
    if P.force_work(raw):
        return "work"
    if P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw):
        return "search"
    if P.is_manual_question(raw) or P.is_strategy_ideas_question(raw):
        return "explain"
    if P.is_chatty(raw):
        return "chat"
    if P.is_product_identity_question(raw):
        return "identity"
    # 短疑问句更像 explain（理解向）
    if "?" in raw or "？" in raw or re.search(r"(吗|呢|什么|怎么|如何)$", raw):
        return "explain"
    return "unknown"


def _detect_regex_kinds(raw: str) -> List[str]:
    """弱兜底专用：按首次命中排序；同跨度闸门胜出。正常对话以 classifier 语意为准。"""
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
    # 打招呼/闲聊：仅正则兜底；模型路径靠 classifier.md
    if P.is_greeting(raw):
        hits.append((0, len(raw), "chat"))
    elif P.is_chatty(raw):
        m = P.CHATTY_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "chat"))
    if P.is_strategy_ideas_question(raw):
        m = P.STRATEGY_IDEAS_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "explain"))
    if P.is_spot_quote_question(raw):
        m = P.SPOT_QUOTE_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "search"))
    if P.is_web_knowledge_question(raw):
        m = P.WEB_KNOWLEDGE_RE.search(raw)
        if m:
            hits.append((m.start(), m.end(), "search"))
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
