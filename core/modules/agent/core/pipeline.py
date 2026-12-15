"""整轮编排：门卫 → loop.runner → present → 落盘 / 猫粮结算。

一个 Provider 干到底：补全一律 ``provider_id``；ntq 时模型调度在 Website。
开发可设 ``NTQ_AGENT_OWN_KEYS=1``：未传 provider 时默认本机 deepseek（仍是 own）。
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.infra.llm.complete import (
    apply_turn_settlement,
    llm_trace,
)
from core.modules.agent.core.infra.llm.turn_context import (
    reset_billing,
    reset_provider_id,
    reset_session_id,
    reset_turn_id,
    set_billing,
    set_provider_id,
    set_session_id,
    set_turn_id,
)
from core.modules.agent.core.infra.context.memory_gate import prepare_turn_memory
from core.modules.agent.core.infra.lab.run_log import maybe_append_lab_run
from core.modules.agent.core.infra.loop.runner import run_until_output
from core.modules.agent.core.infra.loop.types import StepResult
from core.modules.agent.core.infra.memory.session_store import (
    append_turn,
    default_session_id,
)
from core.modules.agent.core.infra.present.finalize import present_outcome
from core.modules.agent.core.infra.provider.provider import resolve_provider
from core.modules.agent.core.policy.conf import PIPELINE_MAX_STEPS, PRODUCT_PROVIDER_ID
from core.modules.agent.core.tools.tool_catalog import ToolCatalog


class RunLoop:
    """门卫 → intent queue → present 收口。"""

    def __init__(self, catalog: ToolCatalog) -> None:
        self._catalog = catalog

    def run(
        self,
        content: str,
        *,
        max_steps: int = PIPELINE_MAX_STEPS,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        del max_steps  # 步数硬顶在各 intent / worker；整轮入口保留签名
        text = str(content or "").strip()
        if not text:
            raise AgentError("消息不能为空")
        from core.modules.agent.core.infra.present.debug_templates import (
            debug_template_reply,
        )

        preview = debug_template_reply(text)
        if preview is not None:
            return {
                "reply": preview,
                "handoff": False,
                "mode": "ask",
                "catfood_spent": 0.0,
                "balance": None,
                "llm_trace": {},
            }
        sid = str(session_id or "").strip() or default_session_id()
        provider = resolve_provider(provider_id)
        if not provider.available:
            raise AgentError(
                provider.unavailable_reason or "当前 Provider 不可用，请检查配置。"
            )
        pid = provider.id
        billing: Dict[str, Any] = {"catfood_spent": 0.0, "balance": None}
        turn_token = None
        provider_token = None
        session_token = set_session_id(sid)
        billing_token = set_billing(billing)
        provider_token = set_provider_id(pid)
        turn_id = ""
        if pid == PRODUCT_PROVIDER_ID:
            turn_id = str(uuid.uuid4())
            billing["turn_id"] = turn_id
            turn_token = set_turn_id(turn_id)
        closed = False
        try:
            result = self._run_body(
                text,
                sid=sid,
                pid=pid,
                billing=billing,
            )
            if turn_id:
                _close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=False,
                )
                closed = True
                result = _run_result(
                    str(result.get("reply") or ""),
                    handoff=bool(result.get("handoff")),
                    billing=billing,
                    session_id=sid,
                )
            _lab_note(question=text, session_id=sid, billing=billing, result=result)
            return result
        except AgentError as exc:
            if turn_id and not closed:
                _close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=True,
                )
                closed = True
            _lab_note(
                question=text,
                session_id=sid,
                billing=billing,
                result=None,
                ok=False,
                error=str(exc),
            )
            raise
        except Exception as exc:
            if turn_id and not closed:
                _close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=True,
                )
                closed = True
            _lab_note(
                question=text,
                session_id=sid,
                billing=billing,
                result=None,
                ok=False,
                error=str(exc),
            )
            raise
        finally:
            reset_turn_id(turn_token)
            reset_provider_id(provider_token)
            reset_session_id(session_token)
            reset_billing(billing_token)

    def _run_body(
        self,
        text: str,
        *,
        sid: str,
        pid: str,
        billing: Dict[str, Any],
    ) -> Dict[str, Any]:
        from core.modules.agent.core.turn_jobs import note_step

        note_step("正在理解这句")
        gate_info = prepare_turn_memory(sid, provider_id=pid, billing=billing)
        billing["_memory"] = gate_info if isinstance(gate_info, dict) else {}

        step = run_until_output(
            user_text=text,
            session_id=sid,
            provider_id=pid,
            billing=billing,
            extras={"catalog": self._catalog},
        )
        short = dict(step.short_patch or {})
        tools_seen = _tools_seen(step, short)
        raw = str(step.output or "").strip()
        note_step("正在整理回复")
        reply = present_outcome(
            text,
            {"reply": raw, "tools_seen": tools_seen},
            provider_id=pid,
            billing=billing,
        )
        used_work = _used_work(short, step)
        billing["route_intent"] = str(
            short.get("root_kind") or short.get("intent") or ""
        ).strip().lower()
        append_turn(
            user=text,
            reply=reply,
            channel=pid,
            handoff=used_work,
            session_id=sid,
        )
        return _run_result(reply, handoff=used_work, billing=billing, session_id=sid)


def _tools_seen(step: StepResult, short: Dict[str, Any]) -> List[Dict[str, Any]]:
    seen: List[Dict[str, Any]] = []
    for row in step.tools_seen or []:
        if isinstance(row, dict):
            seen.append(row)
    for row in short.get("visited") or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("tool") or row.get("name") or "").strip()
        if not name:
            continue
        seen.append(
            {
                "tool": name,
                "ok": bool(row.get("ok", True)),
                "denied": bool(row.get("denied")),
            }
        )
    return seen


def _used_work(short: Dict[str, Any], step: StepResult) -> bool:
    queue = short.get("root_queue") or []
    if "work" in queue:
        return True
    if str(short.get("intent") or "") == "work":
        return True
    if str(short.get("root_kind") or "") == "work":
        return True
    if str(step.summary or "").startswith("work"):
        return True
    return False


def _close_turn(
    turn_id: str,
    *,
    question: str,
    billing: Dict[str, Any],
    abort: bool,
) -> None:
    """成功 settle / 失败 abort；回包覆盖气泡猫粮。not_found（无 hold）静默。"""
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.ai import member_channel

        if not ntq_enabled() or not member_channel.member_token():
            if abort:
                billing["catfood_spent"] = 0.0
            return
        intent = str(billing.get("route_intent") or "").strip().lower()
        if abort:
            snap = member_channel.abort_turn(
                turn_id, question=question, outcome="error", intent=intent
            )
            apply_turn_settlement(billing, snap, aborted=True)
            return
        snap = member_channel.settle_turn(
            turn_id, question=question, outcome="ok", intent=intent
        )
        if isinstance(snap, dict) and snap.get("ok"):
            apply_turn_settlement(billing, snap, aborted=False)
        elif isinstance(snap, dict) and (snap.get("error") or "") == "not_found":
            billing["catfood_spent"] = 0.0
    except Exception:
        if abort:
            billing["catfood_spent"] = 0.0


def _run_result(
    reply: str,
    *,
    handoff: bool,
    billing: Dict[str, Any],
    session_id: str = "",
) -> Dict[str, Any]:
    spent = billing.get("catfood_spent")
    try:
        catfood_spent = round(max(0.0, float(spent or 0)), 2)
    except (TypeError, ValueError):
        catfood_spent = 0.0
    balance = billing.get("balance")
    try:
        balance_out = None if balance is None else round(max(0.0, float(balance)), 2)
    except (TypeError, ValueError):
        balance_out = None
    used_worker = bool(handoff)
    memory_meta = billing.get("_memory") if isinstance(billing, dict) else None
    out: Dict[str, Any] = {
        "reply": str(reply or ""),
        "handoff": used_worker,
        "mode": "work" if used_worker else "ask",
        "catfood_spent": catfood_spent,
        "balance": balance_out,
        "llm_trace": llm_trace(billing),
    }
    if isinstance(memory_meta, dict) and memory_meta:
        out["memory"] = memory_meta
    sid = str(session_id or "").strip()
    if sid:
        from core.modules.agent.core.infra.memory.task_memory import pending_frame_view

        out["pending_frames"] = pending_frame_view(sid)
    from core.modules.agent.core.infra.lab.chain_log import debug_enabled

    if debug_enabled():
        route = billing.get("_route") if isinstance(billing.get("_route"), dict) else {}
        chain = (
            billing.get("_chain_trace")
            if isinstance(billing.get("_chain_trace"), dict)
            else {}
        )
        out["debug"] = {
            "route": route,
            "route_source": str(route.get("source") or ""),
            "chain_ids": [
                str(f.get("id") or "")
                for f in (chain.get("chains") or [])
                if isinstance(f, dict)
            ],
            "chain_trace": chain,
            "lab_dir": "userspace/system/agent/lab",
        }
    return out


def _lab_note(
    *,
    question: str,
    session_id: str,
    billing: Dict[str, Any],
    result: Optional[Dict[str, Any]],
    ok: bool = True,
    error: str = "",
) -> None:
    maybe_append_lab_run(
        question=question,
        session_id=session_id,
        billing=billing,
        result=result,
        ok=ok,
        error=error,
    )
