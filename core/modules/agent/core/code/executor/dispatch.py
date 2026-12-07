"""按队列把每一问交给对应执行器，再按顺序拼段。"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.context.turn_messages import memory_messages
from core.modules.agent.core.code.executor.advice.run import run as run_advice
from core.modules.agent.core.code.executor.confirm.run import run as run_confirm
from core.modules.agent.core.code.executor.feedback.run import run as run_feedback
from core.modules.agent.core.code.executor.gap.run import run as run_gap
from core.modules.agent.core.code.executor.identity.run import run as run_identity
from core.modules.agent.core.code.executor.out_of_scope.run import run as run_out_of_scope
from core.modules.agent.core.code.executor.redline.run import run as run_redline
from core.modules.agent.core.code.executor.guider import pipeline as guide_role
from core.modules.agent.core.code.executor.guider.patterns import is_architecture_question
from core.modules.agent.core.code.reply.present import (
    resolve_present_scenario,
    run_present,
)
from core.modules.agent.core.code.executor.worker import pipeline as worker_role
from core.modules.agent.core.code.memory.dialogue_memory import note_user_idea_if_guided
from core.modules.agent.core.code.memory.task_memory import (
    ensure_worker_task,
    sync_after_worker_reply,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog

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
        action = str(getattr(item, "action", "") or "out_of_scope")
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
    parts: List[str] = []
    handoff = False
    gate = billing.get("_memory") if isinstance(billing.get("_memory"), dict) else {}
    for action, slice_text, continues in jobs:
        reply, used_worker, pack = _run_one(
            catalog,
            action,
            slice_text,
            continues=continues,
            steps=steps,
            session_id=session_id,
            provider_id=provider_id,
            billing=billing,
        )
        if reply:
            parts.append(reply)
        handoff = handoff or used_worker
        if pack:
            billing["_memory"] = {**gate, **pack, "intent_kind": action}
    if "_memory" not in billing or not isinstance(billing.get("_memory"), dict):
        billing["_memory"] = {**gate, "intent_kind": jobs[0][0] if jobs else "explain"}
    else:
        billing["_memory"]["intent_kind"] = ",".join(action for action, _s, _c in jobs)
    reply = "\n\n".join(parts).strip()
    if not reply:
        raise AgentError("模型没有给出回复")
    return reply, handoff


def _run_one(
    catalog: ToolCatalog,
    action: str,
    text: str,
    *,
    continues: bool,
    steps: int,
    session_id: str,
    provider_id: str,
    billing: Dict[str, Any],
) -> Tuple[str, bool, Dict[str, Any]]:
    if action == "identity":
        return run_identity(text), False, {}
    if action == "redline":
        return run_redline(catalog, text, session_id=session_id), False, {}
    if action == "advice":
        return run_advice(text), False, {}
    if action == "gap":
        return run_gap(text), False, {}
    if action == "out_of_scope":
        return run_out_of_scope(text), False, {}
    if action == "confirm":
        return run_confirm(text), False, {}
    if action == "feedback":
        return run_feedback(text), False, {}
    if action == "explain_arch":
        memory, pack = _pack(session_id, "narrow", billing)
        outcome = guide_role.run_architecture(
            text, memory=memory, provider_id=provider_id, billing=billing
        )
        reply = _present(text, outcome, provider_id=provider_id, billing=billing)
        return reply, False, pack
    if action == "work":
        memory, pack = _pack(session_id, "wide", billing)
        ensure_worker_task(session_id, goal=text, continues=continues)
        outcome = worker_role.run(
            catalog,
            text,
            memory=memory,
            max_steps=steps,
            session_id=session_id,
            provider_id=provider_id,
            billing=billing,
        )
        reply = _present(text, outcome, provider_id=provider_id, billing=billing)
        sync_after_worker_reply(session_id, reply=str(reply or ""))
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
    return run_out_of_scope(text), False, {}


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
    guide = guide_role.run_wiki(
        catalog,
        text,
        memory=memory,
        provider_id=provider_id,
        session_id=session_id,
        billing=billing,
    )
    if not guide.get("handoff"):
        reply = _present(text, guide, provider_id=provider_id, billing=billing)
        return reply, False, pack
    memory, wide = _pack(session_id, "wide", billing)
    ensure_worker_task(session_id, goal=text)
    outcome = worker_role.run(
        catalog,
        text,
        memory=memory,
        max_steps=steps,
        session_id=session_id,
        provider_id=provider_id,
        billing=billing,
    )
    merged = _merge_tools_seen(guide.get("tools_seen"), outcome.get("tools_seen"))
    outcome = {**outcome, "tools_seen": merged}
    reply = _present(text, outcome, provider_id=provider_id, billing=billing)
    sync_after_worker_reply(session_id, reply=str(reply or ""))
    return reply, True, wide


def _pack(
    session_id: str,
    lane: str,
    billing: Dict[str, Any],
) -> Tuple[List[Dict[str, str]], Dict[str, Any]]:
    memory, pack = memory_messages(session_id, lane=lane)
    if isinstance(billing.get("_memory"), dict) and lane == "wide":
        billing["_memory"]["lane"] = "wide"
    return memory, pack


def _present(
    user_text: str,
    outcome: Any,
    *,
    provider_id: str,
    billing: Dict[str, Any],
) -> str:
    if isinstance(outcome, str):
        conclusion = outcome.strip()
        tools_seen: Sequence[Any] = ()
    else:
        conclusion = str(outcome.get("reply") or "").strip()
        raw_tools = outcome.get("tools_seen")
        tools_seen = raw_tools if isinstance(raw_tools, list) else ()
    if not conclusion:
        return ""
    scenario = resolve_present_scenario(user_text, tools_seen)
    return run_present(
        conclusion=conclusion,
        scenario=scenario,
        provider_id=provider_id,
        billing=billing,
    )


def _merge_tools_seen(left: Any, right: Any) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for block in (left, right):
        if not isinstance(block, list):
            continue
        for row in block:
            if isinstance(row, dict):
                out.append(row)
    return out
