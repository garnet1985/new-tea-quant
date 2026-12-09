"""按队列把每一问交给对应执行器；最终文案收尾交给 reply 服务。"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from core.modules.agent_legacy.contracts import AgentError
from core.modules.agent_legacy.core.code.context.turn_messages import memory_messages
from core.modules.agent_legacy.core.code.executor.advice.run import run as run_advice
from core.modules.agent_legacy.core.code.executor.confirm.run import run as run_confirm
from core.modules.agent_legacy.core.code.executor.feedback.run import run as run_feedback
from core.modules.agent_legacy.core.code.executor.gap.run import run as run_gap
from core.modules.agent_legacy.core.code.executor.identity.run import run as run_identity
from core.modules.agent_legacy.core.code.executor.chat.run import run as run_chat
from core.modules.agent_legacy.core.code.executor.unknown.run import run as run_unknown
from core.modules.agent_legacy.core.code.executor.redline.run import run as run_redline
from core.modules.agent_legacy.core.code.executor.explain import pipeline as explain_role
from core.modules.agent_legacy.core.code.executor.explain.patterns import is_architecture_question
from core.modules.agent_legacy.core.code.reply.finalize import (
    merge_queue_replies,
    present_outcome,
)
from core.modules.agent_legacy.core.code.executor.worker import pipeline as worker_role
from core.modules.agent_legacy.core.code.executor.worker.work_lanes import (
    format_task_kind,
    is_go_now,
    is_plan_confirm_utterance,
    resolve_work_tool_gate,
)
from core.modules.agent_legacy.core.code.memory.dialogue_memory import note_user_idea_if_guided
from core.modules.agent_legacy.core.code.memory.task_memory import (
    ensure_worker_task,
    get_task,
    handoff_active,
    patch_task,
    sync_after_worker_reply,
)
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog

Job = Tuple[str, str, bool]
_IDEA_ACTIONS = {"explain", "explain_arch", "work", "advice"}


def jobs_from_route(decision: Any, text: str) -> List[Job]:
    """只认 ``plan``（用户顺序）。没有计划就空列表。"""
    plan = getattr(decision, "plan", ())
    if not isinstance(plan, tuple) or not plan:
        return []
    single = len(plan) == 1
    jobs: List[Job] = []
    for item in plan:
        action = str(getattr(item, "action", "") or "unknown")
        slice_text = str(getattr(item, "text", "") or "").strip() or text
        continues = bool(getattr(item, "continues", False))
        probe = slice_text if not single else (slice_text or text)
        if action == "explain" and is_architecture_question(probe):
            action = "explain_arch"
        jobs.append((action, slice_text or text, continues))
    return jobs


def run_queue(
    catalog: ToolCatalog,
    decision: Any,
    text: str,
    *,
    steps: int,
    session_id: str,
    provider_id: str,
    billing: Dict[str, Any],
) -> Tuple[str, bool]:
    jobs = jobs_from_route(decision, text)
    if any(action in _IDEA_ACTIONS for action, _slice, _cont in jobs):
        note_user_idea_if_guided(session_id, text)
    parts: List[Tuple[str, str]] = []
    handoff = False
    gate = billing.get("_memory") if isinstance(billing.get("_memory"), dict) else {}
    tone = str(getattr(decision, "tone", "") or "neutral")
    for action, slice_text, continues in jobs:
        reply, used_worker, pack = _run_one(
            catalog,
            action,
            slice_text,
            continues=continues,
            tone=tone,
            steps=steps,
            session_id=session_id,
            provider_id=provider_id,
            billing=billing,
        )
        if reply:
            parts.append((slice_text, reply))
        handoff = handoff or used_worker
        if pack:
            billing["_memory"] = {**gate, **pack, "intent_kind": action}
    if "_memory" not in billing or not isinstance(billing.get("_memory"), dict):
        billing["_memory"] = {**gate, "intent_kind": jobs[0][0] if jobs else "explain"}
    else:
        billing["_memory"]["intent_kind"] = ",".join(action for action, _s, _c in jobs)
    reply = merge_queue_replies(parts)
    if not reply:
        raise AgentError("模型没有给出回复")
    return reply, handoff


def _run_one(
    catalog: ToolCatalog,
    action: str,
    text: str,
    *,
    continues: bool,
    tone: str = "neutral",
    steps: int,
    session_id: str,
    provider_id: str,
    billing: Dict[str, Any],
) -> Tuple[str, bool, Dict[str, Any]]:
    if action == "identity":
        reply = run_identity(text)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "redline":
        reply = run_redline(catalog, text, session_id=session_id)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "advice":
        reply = run_advice(text)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "gap":
        reply = run_gap(text)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "chat":
        memory, pack = _pack(session_id, "narrow", billing)
        reply = run_chat(
            text,
            catalog=catalog,
            memory=memory,
            provider_id=provider_id,
            billing=billing,
        )
        _note_act(billing, action=action, lane="chat")
        return reply, False, pack
    if action == "unknown":
        reply = run_unknown(text)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "confirm":
        reply = run_confirm(text)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "feedback":
        reply = run_feedback(text, tone=tone)
        _note_act(billing, action=action, lane="fixed")
        return reply, False, {}
    if action == "explain_arch":
        memory, pack = _pack(session_id, "narrow", billing)
        outcome = explain_role.run_architecture(
            text, memory=memory, provider_id=provider_id, billing=billing
        )
        reply = present_outcome(
            text, outcome, provider_id=provider_id, billing=billing
        )
        _note_act(
            billing,
            action="explain_arch",
            lane="explain.arch",
            tools_seen=outcome.get("tools_seen") if isinstance(outcome, dict) else (),
        )
        return reply, False, pack
    if action == "work":
        memory, pack = _pack(session_id, "wide", billing)
        existing = get_task(session_id)
        existing_kind = str((existing or {}).get("kind") or "")
        pending = str((existing or {}).get("pending") or "")
        in_handoff = handoff_active(existing)
        lane, work_kind, allow, force_cont = resolve_work_tool_gate(
            text,
            continues=continues,
            existing_task_kind=existing_kind,
            pending=pending,
            handoff_resume=in_handoff,
        )
        use_continues = continues or force_cont or in_handoff
        task_kind = format_task_kind(lane, work_kind) if lane else "worker"
        binding = {}
        if lane:
            binding["lane"] = lane
        if work_kind:
            binding["work_kind"] = work_kind
        ensure_worker_task(
            session_id,
            goal=text,
            continues=use_continues,
            kind=task_kind if not use_continues else existing_kind or task_kind,
            binding_updates=binding or None,
        )
        if force_cont and task_kind and not in_handoff:
            clear_pend = bool(pending) and is_go_now(
                text, pending=pending, loose=True
            )
            patch_task(
                session_id,
                kind=task_kind,
                status="active",
                pending="" if clear_pend else None,
                binding_updates=binding or None,
            )
        outcome = worker_role.run(
            catalog,
            text,
            memory=memory,
            max_steps=steps,
            session_id=session_id,
            provider_id=provider_id,
            billing=billing,
            allowed_tool_names=sorted(allow) if allow is not None else None,
            work_lane=lane or "",
            work_kind=work_kind or "",
        )
        reply = present_outcome(
            text, outcome, provider_id=provider_id, billing=billing
        )
        sync_after_worker_reply(session_id, reply=str(reply or ""))
        _note_act(
            billing,
            action="work",
            lane=f"work.{lane}" if lane else "work",
            tools_seen=outcome.get("tools_seen") if isinstance(outcome, dict) else (),
            handoff=True,
        )
        return reply, True, pack
    if action == "explain":
        return _run_explain(
            catalog,
            text,
            steps=steps,
            session_id=session_id,
            provider_id=provider_id,
            billing=billing,
        )
    reply = run_unknown(text)
    _note_act(billing, action=action or "unknown", lane="fixed")
    return reply, False, {}


def _run_explain(
    catalog: ToolCatalog,
    text: str,
    *,
    steps: int,
    session_id: str,
    provider_id: str,
    billing: Dict[str, Any],
) -> Tuple[str, bool, Dict[str, Any]]:
    memory, pack = _pack(session_id, "narrow", billing)
    guide = explain_role.run_wiki(
        catalog,
        text,
        memory=memory,
        provider_id=provider_id,
        session_id=session_id,
        billing=billing,
    )
    if not guide.get("handoff"):
        reply = present_outcome(
            text, guide, provider_id=provider_id, billing=billing
        )
        _note_act(
            billing,
            action="explain",
            lane="explain.find",
            tools_seen=guide.get("tools_seen"),
        )
        return reply, False, pack
    memory, wide = _pack(session_id, "wide", billing)
    existing = get_task(session_id)
    existing_kind = str((existing or {}).get("kind") or "")
    pending = str((existing or {}).get("pending") or "")
    lane, work_kind, allow, _force = resolve_work_tool_gate(
        text,
        continues=False,
        existing_task_kind=existing_kind,
        pending=pending,
    )
    task_kind = format_task_kind(lane, work_kind) if lane else "worker"
    binding = {}
    if lane:
        binding["lane"] = lane
    if work_kind:
        binding["work_kind"] = work_kind
    ensure_worker_task(
        session_id,
        goal=text,
        kind=task_kind,
        binding_updates=binding or None,
    )
    outcome = worker_role.run(
        catalog,
        text,
        memory=memory,
        max_steps=steps,
        allowed_tool_names=sorted(allow) if allow is not None else None,
        work_lane=lane or "",
        work_kind=work_kind or "",
        session_id=session_id,
        provider_id=provider_id,
        billing=billing,
    )
    merged = _merge_tools_seen(guide.get("tools_seen"), outcome.get("tools_seen"))
    outcome = {**outcome, "tools_seen": merged}
    reply = present_outcome(
        text, outcome, provider_id=provider_id, billing=billing
    )
    sync_after_worker_reply(session_id, reply=str(reply or ""))
    _note_act(
        billing,
        action="explain",
        lane="explain.find→work",
        tools_seen=merged,
        handoff=True,
    )
    return reply, True, wide


def _note_act(
    billing: Dict[str, Any],
    *,
    action: str,
    lane: str,
    tools_seen: Any = None,
    handoff: bool = False,
) -> None:
    """开发诊断：记下本 action 的 lane、工具；paths 由工具名在 at 里映射。"""
    tools: List[str] = []
    if isinstance(tools_seen, list):
        for row in tools_seen:
            if not isinstance(row, dict):
                continue
            name = str(row.get("tool") or "").strip()
            if not name:
                continue
            if "ok" in row:
                tools.append(f"{name}{'✓' if row.get('ok') else '✗'}")
            else:
                tools.append(name)
    acts = billing.get("_acts")
    if not isinstance(acts, list):
        acts = []
        billing["_acts"] = acts
    acts.append(
        {
            "action": str(action or ""),
            "lane": str(lane or ""),
            "tools": tools,
            "handoff": bool(handoff),
        }
    )


def _pack(
    session_id: str,
    lane: str,
    billing: Dict[str, Any],
) -> Tuple[List[Dict[str, str]], Dict[str, Any]]:
    memory, pack = memory_messages(session_id, lane=lane)
    if isinstance(billing.get("_memory"), dict) and lane == "wide":
        billing["_memory"]["lane"] = "wide"
    return memory, pack


def _merge_tools_seen(left: Any, right: Any) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for block in (left, right):
        if not isinstance(block, list):
            continue
        for row in block:
            if isinstance(row, dict):
                out.append(row)
    return out
