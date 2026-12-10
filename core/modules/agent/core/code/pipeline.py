"""DEPRECATED — legacy 整轮编排；由 ``infra/loop`` + ``intents`` 取代后删除。

原：运行循环：门卫 → Nav → 按队列分发执行器。
一个 Provider 干到底：补全一律 ``provider_id``；ntq 时模型调度在 Website。
开发可设 ``NTQ_AGENT_OWN_KEYS=1``：未传 provider 时默认本机 deepseek（仍是 own）。
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.policy.conf import PIPELINE_MAX_STEPS, PRODUCT_PROVIDER_ID
from core.modules.agent.core.code.executor.dispatch import run_queue
from core.modules.agent.core.code.executor.shared.complete import (
    apply_turn_settlement,
    llm_trace,
)
from core.modules.agent.core.code.executor.shared.turn_context import (
    reset_billing,
    reset_provider_id,
    reset_session_id,
    reset_turn_id,
    set_billing,
    set_provider_id,
    set_session_id,
    set_turn_id,
)
from core.modules.agent.core.code.nav.router import route as navigate
from core.modules.agent.core.code.infra.provider.provider import resolve_provider
from core.modules.agent.core.code.infra.context.memory_gate import prepare_turn_memory
from core.modules.agent.core.code.infra.memory.session_store import (
    append_turn,
    default_session_id,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


class RunLoop:
    """门卫 → Nav → 按队列分发；回复服务在 reply。"""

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
        text = str(content or "").strip()
        if not text:
            raise AgentError("消息不能为空")
        steps = int(max_steps)
        if steps < 1 or steps > PIPELINE_MAX_STEPS:
            raise AgentError(f"一轮最多 {PIPELINE_MAX_STEPS} 次模型调用")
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
                steps=steps,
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
                # settle 覆盖 billing 后，气泡总额与流水对齐
                result = _run_result(
                    str(result.get("reply") or ""),
                    handoff=bool(result.get("handoff")),
                    billing=billing,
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
        steps: int,
        sid: str,
        pid: str,
        billing: Dict[str, Any],
    ) -> Dict[str, Any]:
        gate_info = prepare_turn_memory(sid, provider_id=pid, billing=billing)
        billing["_memory"] = gate_info if isinstance(gate_info, dict) else {}

        # 准则：框架态用本地 md（可改）；产品态（Provider=ntq）由官网在
        # chat/completions 服务端强制注入，不依赖本机拉 policy API。
        decision = navigate(text, provider_id=pid, billing=billing, session_id=sid)
        reply, handoff = run_queue(
            self._catalog,
            decision,
            text,
            steps=steps,
            session_id=sid,
            provider_id=pid,
            billing=billing,
        )
        append_turn(
            user=text, reply=reply, channel=pid, handoff=handoff, session_id=sid
        )
        return _run_result(reply, handoff=handoff, billing=billing)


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
        if abort:
            snap = member_channel.abort_turn(
                turn_id, question=question, outcome="error"
            )
            apply_turn_settlement(billing, snap, aborted=True)
            return
        snap = member_channel.settle_turn(turn_id, question=question, outcome="ok")
        if isinstance(snap, dict) and snap.get("ok"):
            apply_turn_settlement(billing, snap, aborted=False)
        elif isinstance(snap, dict) and (snap.get("error") or "") == "not_found":
            # 本轮无 upstream hold（纯本地文案）
            billing["catfood_spent"] = 0.0
    except Exception:
        if abort:
            billing["catfood_spent"] = 0.0


def _run_result(
    reply: str,
    *,
    handoff: bool,
    billing: Dict[str, Any],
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
    # mode：给 UI/BFF 的简写（是否进过执行者）；语义上等于 handoff，不是 ntq.phase。
    used_worker = bool(handoff)
    memory_meta = billing.get("_memory") if isinstance(billing, dict) else None
    out: Dict[str, Any] = {
        "reply": str(reply or ""),
        "handoff": used_worker,
        "mode": "work" if used_worker else "ask",
        "catfood_spent": catfood_spent,
        "balance": balance_out,
        # 开发电表：每步 phase/intent/字符/token/猫粮预览；不替代 settle 总额
        "llm_trace": llm_trace(billing),
    }
    if isinstance(memory_meta, dict) and memory_meta:
        out["memory"] = memory_meta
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
    """调试旁路：默认关；写盘失败不得影响正式对话。"""
    from core.modules.agent.core.code.infra.lab.run_log import maybe_append_lab_run

    maybe_append_lab_run(
        question=question,
        session_id=session_id,
        billing=billing,
        result=result,
        ok=ok,
        error=error,
    )
