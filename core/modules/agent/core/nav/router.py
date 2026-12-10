"""Navigator：意图 → 有序处理清单。补全打当前 Provider（由调用方传入）。"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.policy.conf import NAVIGATOR_MODE_ENV
from core.modules.agent.core.intents.explain.patterns import (
    ARCHITECTURE_RE,
    is_architecture_question,
)
from core.modules.agent.core.nav import patterns as P
from core.modules.agent.core.nav.classifier import classify_route
from core.modules.agent.core.nav.gaps import overlay_gap
from core.modules.agent.core.nav.plan import PlanItem, TurnPlan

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
    r"继续|接着|接着说|接着做|接着干|接着来|然后呢|下一步呢|那个呢|"
    r"继续上一步|继续刚才|继续之前|接着上一步|往下|往下走|往下进行|"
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
        decision = _overlay_go_now(
            regex_route(raw), raw, session_id=sid
        )
        note_route(billing, decision, source="regex")
        return decision

    pid = str(provider_id or "").strip()
    if not pid:
        decision = _overlay_go_now(
            regex_route(raw), raw, session_id=sid
        )
        note_route(billing, decision, source="regex")
        return decision

    memory_block = _nav_memory_block(sid)
    plan = classify_route(
        raw, provider_id=pid, billing=billing, memory_block=memory_block
    )
    if plan is not None:
        # 语意分流为准；短句执行 / 有待确认时硬补 work+continues。
        decision = _overlay_go_now(
            route_from_plan(plan, raw),
            raw,
            session_id=sid,
            provider_id=pid,
            billing=billing,
        )
        note_route(billing, decision, source="model")
        return decision
    decision = _overlay_go_now(
        regex_route(raw),
        raw,
        session_id=sid,
        provider_id=pid,
        billing=billing,
    )
    note_route(billing, decision, source="regex")
    return decision


def _nav_memory_block(session_id: str) -> str:
    """分流器上下文：对话态 + 任务投影 + **最近几轮原文**。

    缺最近原文时，「抱歉，深科技」这类指代/纠错模型看不见上一轮，
    会瞎标 work。此处只投薄切片，不是全文 transcript。
    """
    sid = str(session_id or "").strip()
    if not sid:
        return ""
    parts: List[str] = []
    try:
        from core.modules.agent.core.infra.memory.dialogue_memory import (
            dialogue_projection,
        )
        from core.modules.agent.core.infra.memory.task_memory import task_projection
        from core.modules.agent.core.policy.conf import (
            NAV_RECENT_REPLY_CHARS,
            NAV_RECENT_TURNS,
        )

        for block in (dialogue_projection(sid), task_projection(sid)):
            text = str(block or "").strip()
            if text:
                parts.append(text)
        recent = _nav_recent_dialogue(
            sid,
            turns=int(NAV_RECENT_TURNS),
            reply_chars=int(NAV_RECENT_REPLY_CHARS),
        )
        if recent:
            parts.append(recent)
    except Exception:
        return "\n\n".join(parts)
    return "\n\n".join(parts)


def _nav_recent_dialogue(
    session_id: str, *, turns: int = 2, reply_chars: int = 280
) -> str:
    """最近 N 轮 user/assistant 原文，供分流理解指代与纠错。"""
    try:
        from core.modules.agent.core.infra.memory.session_store import recent_turns
    except Exception:
        return ""
    n = max(1, int(turns or 1))
    rows = recent_turns(session_id, limit=n)
    if not rows:
        return ""
    clip = max(40, int(reply_chars or 280))
    lines: List[str] = ["最近对话："]
    # recent_turns 已是 user/assistant 交错；按对展示
    i = 0
    while i < len(rows):
        row = rows[i]
        role = str(row.get("role") or "")
        content = str(row.get("content") or "").strip()
        if role == "user" and content:
            lines.append(f"- 用户：{content}")
            if i + 1 < len(rows) and str(rows[i + 1].get("role") or "") == "assistant":
                reply = str(rows[i + 1].get("content") or "").strip()
                if reply:
                    if len(reply) > clip:
                        reply = reply[: clip - 1].rstrip() + "…"
                    lines.append(f"- 助理：{reply}")
                i += 2
                continue
        elif role == "assistant" and content:
            reply = content if len(content) <= clip else content[: clip - 1].rstrip() + "…"
            lines.append(f"- 助理：{reply}")
        i += 1
    if len(lines) <= 1:
        return ""
    return "\n".join(lines)


def nav_user_with_memory(text: str, session_id: str = "") -> str:
    """二级分流 / 薄 LLM：记忆块 + 本轮原文（无 session 则纯原文）。"""
    raw = str(text or "").strip()
    sid = str(session_id or "").strip()
    if not sid or not raw:
        return raw
    try:
        block = _nav_memory_block(sid)
    except Exception:
        block = ""
    if not block:
        return raw
    return f"{block}\n\n用户本轮：\n{raw}"


def _is_resume_utterance(text: str) -> bool:
    return bool(_RESUME_RE.fullmatch(str(text or "").strip()))


def _overlay_go_now(
    decision: Route,
    text: str,
    *,
    session_id: str = "",
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> Route:
    """短句「执行」/ 待确认子分流：钉住 work，禁止落 unknown/chat。

    有 pending 时用 LLM pending 分流（无 provider 则正则）。clarify/revise/abort
    仍钉 work+continues（好 pin 入口），但不开干 overlay。
    「继续 / 继续上一步」优先 resume，不抢成 work。
    """
    from core.modules.agent.core.intents.work.pending_nav import (
        INTENT_CLARIFY,
        INTENT_CONFIRM,
        INTENT_REVISE,
        INTENT_ABORT,
        classify_pending_turn,
    )
    from core.modules.agent.core.intents.work_lanes import (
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
    digest = ""
    sid = str(session_id or "").strip()
    if sid:
        try:
            from core.modules.agent.core.infra.memory.task_memory import get_task

            task = get_task(sid)
            pending = str((task or {}).get("pending") or "")
            digest = str((task or {}).get("working_digest") or "").strip()
        except Exception:
            pending = ""
            digest = ""
    if P.is_name_correction(raw) or P.is_bare_symbol_probe(raw):
        # 纠错票名绝不开干 / 不改写为 work
        return decision

    pending_intent = ""
    if pending:
        bill = billing if isinstance(billing, dict) else None
        cached = ""
        if bill is not None:
            cached = str(bill.get("_pending_intent") or "").strip().lower()
        if cached:
            pending_intent = cached
        else:
            pending_intent = classify_pending_turn(
                raw,
                pending=pending,
                digest=digest,
                provider_id=str(provider_id or "").strip(),
                billing=bill,
                session_id=sid,
            )
            if bill is not None and pending_intent:
                bill["_pending_intent"] = pending_intent

    def _force_work(*extra_flags: str) -> Route:
        flags = tuple(dict.fromkeys([*(decision.flags or ()), *extra_flags]))
        return Route(
            kind="work",
            queue=("work",),
            tone=decision.tone or "neutral",
            plan=(PlanItem(i=1, action="work", text=raw, continues=True),),
            flags=flags,
        )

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

    # 待确认 hold：钉 work 续跑，不开干
    if pending_intent in {
        INTENT_CLARIFY,
        INTENT_REVISE,
        INTENT_ABORT,
    }:
        return _force_work("pending_hold_overlay", pending_intent)

    short = is_plan_confirm_utterance(raw)
    loose = is_go_now(
        raw, pending=pending, loose=True, pending_intent=pending_intent
    )
    if pending_intent == INTENT_CONFIRM:
        short = True
        loose = True
    if not short and not loose:
        return decision
    kind = str(decision.kind or "")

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
    from core.modules.agent.core.intents.work_lanes import (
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
    仅：缺口表 overlay（confirm 已在 parse 阶段 coerce 掉，不作 root）。
    """
    single = len(plan.items) == 1
    items: List[PlanItem] = []
    for item in plan.items:
        probe = item.text or (text if single else "")
        action = str(item.action or "")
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
    return Route(
        kind=actions[0],
        queue=tuple(actions),
        tone=plan.tone,
        plan=tuple(items),
    )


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
        elif P.is_name_correction(raw) or P.is_bare_symbol_probe(raw):
            # 短票名/纠错无 SPOT_QUOTE 字面，仍走 search
            hits.append((0, len(raw), "search"))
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
