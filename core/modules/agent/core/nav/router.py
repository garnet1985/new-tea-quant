"""Navigator：意图 → 有序处理清单。补全打当前 Provider（由调用方传入）。

分流架构（DEC：LLM 全权语义，正则只做非语义硬闸）：
- **LLM 是唯一语义大脑**；瞬时失败重试一次，仍失败才降级正则（标记 degraded）。
- **状态契约**在 LLM 之前短路（DEC-11 确定性白名单，零模型调用）：
  pending 白名单确认/叫停 → 钉 work；纯续跑口令 → 钉 resume。
- **红线安全网**只往安全方向加码（收益保证模式漏拦时补拦），永不改写模型语义方向。
- **正则不得 override**：语义正则仅存活于降级路径（regex_route，评测兼当降级基线）。
"""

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
    pid = str(provider_id or "").strip()
    regex_mode = key == "regex" or not pid

    # 0. 状态契约短路（DEC-11：pending 白名单 / 纯续跑口令，零模型调用；
    #    降级模式下 pending 分类走纯正则，不打 LLM）
    contract = _state_contract(
        raw,
        session_id=sid,
        provider_id="" if regex_mode else pid,
        billing=billing,
    )
    if contract is not None:
        note_route(billing, contract, source="contract")
        return contract

    if regex_mode:
        decision = regex_route(raw)
        note_route(billing, decision, source="regex")
        return decision

    memory_block = _nav_memory_block(sid)
    # 1. LLM 语义主判；瞬时失败重试一次
    plan = classify_route(
        raw, provider_id=pid, billing=billing, memory_block=memory_block
    )
    if plan is None:
        plan = classify_route(
            raw, provider_id=pid, billing=billing, memory_block=memory_block
        )
    if plan is not None:
        decision = _redline_safety_net(route_from_plan(plan, raw), raw)
        note_route(billing, decision, source="model")
        return decision
    # 2. 降级：正则兜底，显式标记（debug / lab 可统计「换脑」频率）
    decision = regex_route(raw)
    note_route(billing, decision, source="regex", degraded=True)
    return decision


def _nav_memory_block(session_id: str) -> str:
    """分流器上下文：对话态 + 任务投影 + 正在做的策略事实 + 最近几轮原文。

    「正在做」来自设置里的策略名、key、入场，不靠截断后的聊天记录。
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

        from core.modules.agent.core.intents.work.strategy_plan import working_fact_block

        for block in (dialogue_projection(sid), task_projection(sid), working_fact_block(sid)):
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


def _state_contract(
    text: str,
    *,
    session_id: str = "",
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> Optional[Route]:
    """状态契约（非语义，零模型调用优先）：只收紧，不做语义理解。

    - 纯续跑口令（封闭集 fullmatch）→ resume
    - 有 pending → classify_pending_turn（白名单先行，歧义才进 LLM）；
      confirm / clarify / revise / abort 一律钉 work（不开干由 intent 内部保证）
    - 纠错票名 / 短票名探针不是确认口令（「选这个」白名单除外）→ 交回语义大脑
    - 不命中任何契约 → None（正常走 LLM）
    """
    from core.modules.agent.core.intents.work.pending_nav import classify_pending_turn

    raw = str(text or "").strip()
    if not raw:
        return None
    if re.fullmatch(r"先放下|先放一下", raw):
        sid_park = str(session_id or "").strip()
        if sid_park:
            try:
                from core.modules.agent.core.infra.memory.task_memory import (
                    get_task,
                    park_focus,
                )

                if get_task(sid_park):
                    park_focus(sid_park)
                    return Route(
                        kind="chat",
                        queue=("chat",),
                        plan=(PlanItem(i=1, action="chat", text=raw),),
                        flags=("user_parked",),
                    )
            except Exception:
                pass
    if P.is_resume_utterance(raw):
        sid_resume = str(session_id or "").strip()
        if sid_resume:
            try:
                from core.modules.agent.core.infra.memory.task_memory import (
                    get_shelf,
                    get_task,
                    restore_shelf,
                )

                if not get_task(sid_resume) and get_shelf(sid_resume):
                    restore_shelf(sid_resume)
                    return Route(
                        kind="work",
                        queue=("work",),
                        plan=(PlanItem(i=1, action="work", text=raw, continues=True),),
                        flags=("shelf_restore",),
                    )
            except Exception:
                pass
        return Route(
            kind="resume",
            queue=("resume",),
            plan=(PlanItem(i=1, action="resume", text=raw, continues=True),),
            flags=("resume_contract",),
        )

    sid = str(session_id or "").strip()
    if not sid:
        return None
    pending = ""
    digest = ""
    try:
        from core.modules.agent.core.infra.memory.task_memory import get_task

        task = get_task(sid)
        pending = str((task or {}).get("pending") or "")
        digest = str((task or {}).get("working_digest") or "").strip()
    except Exception:
        return None
    if not pending:
        return None

    bill = billing if isinstance(billing, dict) else None
    pending_intent = ""
    if bill is not None:
        pending_intent = str(bill.get("_pending_intent") or "").strip().lower()
    if not pending_intent:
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
    if not pending_intent:
        return None

    from core.modules.agent.core.intents.work.pending_nav import INTENT_ASIDE

    if pending_intent == INTENT_ASIDE:
        from core.modules.agent.core.intents.work.confirm import release_pending_plan

        if bill is not None:
            bill["_aside"] = raw
        release_pending_plan(sid)
        return None

    # 纠错票名 / 短票名探针不是确认口令 → 交回语义大脑；
    # 但白名单分类为 confirm（含非保守默认确认的「选这个」）优先于票名形状
    from core.modules.agent.core.intents.work.pending_nav import INTENT_CONFIRM

    if (P.is_name_correction(raw) or P.is_bare_symbol_probe(raw)) and (
        pending_intent != INTENT_CONFIRM
    ):
        return None
    return Route(
        kind="work",
        queue=("work",),
        plan=(PlanItem(i=1, action="work", text=raw, continues=True),),
        flags=("pending_contract", pending_intent),
    )


def _redline_safety_net(decision: Route, text: str) -> Route:
    """红线安全网：模型漏拦「收益保证」时补拦。只往安全方向加码，永不放宽。

    仅匹配高精度收益保证模式（稳赚/保本/保证赚钱）；荐股类模式误报率高
    （否定句如「我不是要你荐股」会误伤），不进安全网。
    """
    raw = str(text or "").strip()
    if not raw or not P.is_profit_guarantee(raw):
        return decision
    if decision.kind == "redline" or "redline" in (decision.queue or ()):
        return decision
    return Route(
        kind="redline",
        queue=("redline",),
        tone=decision.tone,
        plan=(PlanItem(i=1, action="redline", text=raw),),
        flags=tuple(dict.fromkeys([*(decision.flags or ()), "redline_safety_net"])),
    )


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

    if P.is_resume_utterance(raw) and not is_plan_confirm_utterance(raw):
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
def note_route(
    billing: Optional[Dict[str, Any]],
    decision: Route,
    *,
    source: str,
    degraded: bool = False,
) -> None:
    """C5：把分流结果写入 billing，进 llm_trace 便于抓错分流。degraded=LLM 失败换脑。"""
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
    if degraded:
        entry["degraded"] = True
    if flag_map:
        entry["flags"] = flag_map
        billing["_route_flags"] = flag_map
    billing["_route"] = entry


def route_from_kinds(kinds: List[str], text: str = "") -> Route:
    """正则兜底：kinds 已是用户出现序。每项文本是整句。"""
    ordered = [k for k in kinds if k] or ["explain"]
    continues = bool(_CONTINUE_RE.fullmatch(str(text or "").strip()))
    items = [
        PlanItem(i=index, action=kind, text=text, continues=continues)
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
    """模型计划按用户顺序保留、同 action 合并。不重排、不做正则改写。"""
    items: List[PlanItem] = []
    for item in plan.items:
        items.append(
            PlanItem(
                i=item.i,
                action=item.action,
                text=item.text,
                continues=item.continues,
            )
        )
    if not items:
        items = [PlanItem(i=1, action="unknown", text=text)]
    # 同 action 多问合并（「夏普是什么，索提诺又是什么」= explain×2）：queue 不得重复执行同一 intent
    actions: List[str] = []
    kept: List[PlanItem] = []
    for item in items:
        if item.action in actions:
            continue
        actions.append(item.action)
        kept.append(item)
    items = kept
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

    return _order_hits(hits) or [_fallback_kind(raw)]


def _fallback_kind(raw: str) -> str:
    """正则兜底无命中时的默认。

    非中文（含乱码、英文无产品词）→ unknown：降级路径对这类输入没有可靠
    判断力，默认 explain 会「拿说明书问答硬套一切」（probe I33/I34 的教训）。
    中文 → explain（中文口语下正则失配仍有价值）。
    """
    if not re.search(r"[\u4e00-\u9fff]", raw):
        return "unknown"
    return "explain"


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
    item = PlanItem(i=1, action="unknown", text="")
    return Route(kind="unknown", queue=("unknown",), plan=(item,))


def _mode_from_env() -> str:
    raw = os.environ.get(NAVIGATOR_MODE_ENV, "").strip().lower()
    if raw == "regex":
        return "regex"
    return "model"
