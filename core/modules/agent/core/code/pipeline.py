"""运行循环：锁定 Provider → ask(Navigator) → work* → present?。

一个 Provider 干到底：补全一律 ``provider_id``；ntq 时模型调度在 Website。
开发可设 ``NTQ_AGENT_OWN_KEYS=1``：未传 provider 时默认本机 deepseek（仍是 own）。
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.conf.conf import PIPELINE_MAX_STEPS, PRODUCT_PROVIDER_ID
from core.modules.agent.core.code.executor.guider import pipeline as guide_role
from core.modules.agent.core.code.executor.shared.complete import apply_turn_settlement
from core.modules.agent.core.code.executor.shared.present import (
    resolve_present_scenario,
    run_present,
)
from core.modules.agent.core.code.executor.shared.prompt_loader import load_prompt, load_reply
from core.modules.agent.core.code.executor.shared.turn_context import (
    reset_turn_id,
    set_turn_id,
)
from core.modules.agent.core.code.executor.shared.use_tool import use_tool
from core.modules.agent.core.code.executor.worker import pipeline as worker_role
from core.modules.agent.core.code.navigator.advice_reply import format_advice_reply
from core.modules.agent.core.code.navigator.router import route as navigate
from core.modules.agent.core.code.provider.provider import resolve_provider
from core.modules.agent.core.code.session.context_pack import build_session_memory
from core.modules.agent.core.code.session.memory_gate import prepare_turn_memory
from core.modules.agent.core.code.session.dialogue_memory import (
    note_user_idea_if_guided,
)
from core.modules.agent.core.code.session.session_store import (
    append_turn,
    default_session_id,
    update_state_from_tool,
)
from core.modules.agent.core.code.session.task_memory import (
    ensure_worker_task,
    sync_after_worker_reply,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.userspace.prompts import append_userspace_prompt


class RunLoop:
    """Provider → ask → work* → present?。"""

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
            return result
        except AgentError:
            if turn_id and not closed:
                _close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=True,
                )
                closed = True
            raise
        except Exception:
            if turn_id and not closed:
                _close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=True,
                )
                closed = True
            raise
        finally:
            reset_turn_id(turn_token)

    def _run_body(
        self,
        text: str,
        *,
        steps: int,
        sid: str,
        pid: str,
        billing: Dict[str, Any],
    ) -> Dict[str, Any]:
        # 记忆门卫：够用→业务；不够用→先管控（compact）
        gate_info = prepare_turn_memory(sid, provider_id=pid, billing=billing)

        # 准则：框架态用本地 md（可改）；产品态（Provider=ntq）由官网在
        # chat/completions 服务端强制注入，不依赖本机拉 policy API。
        decision = navigate(text, provider_id=pid, billing=billing, session_id=sid)

        if decision.kind in ("guide", "guide_arch", "worker"):
            note_user_idea_if_guided(sid, text)

        # 按意图车道组投影（worker=wide，其余=narrow）
        lane = "wide" if decision.kind == "worker" else "narrow"
        memory, pack_meta = _memory_messages(sid, lane=lane)
        billing["_memory"] = {
            **(gate_info if isinstance(gate_info, dict) else {}),
            **(pack_meta if isinstance(pack_meta, dict) else {}),
            "intent_kind": decision.kind,
        }

        if decision.kind == "identity":
            reply = load_reply("intro")
            append_turn(
                user=text, reply=reply, channel=pid, handoff=False, session_id=sid
            )
            return _run_result(reply, handoff=False, billing=billing)

        if decision.kind == "advice":
            _track_local_prompt(
                kind="advice",
                question=text,
                intent="advice",
            )
            result = use_tool(self._catalog, "list_strategy_summaries", {})
            update_state_from_tool(result, sid)
            reply = format_advice_reply(
                text, session_id=sid, summaries_result=result
            )
            append_turn(
                user=text, reply=reply, channel=pid, handoff=False, session_id=sid
            )
            return _run_result(reply, handoff=False, billing=billing)

        if decision.kind == "out_of_scope":
            _track_local_prompt(
                kind="oos",
                question=text,
                intent="out_of_scope",
            )
            reply = load_reply("out_of_scope")
            append_turn(
                user=text, reply=reply, channel=pid, handoff=False, session_id=sid
            )
            return _run_result(reply, handoff=False, billing=billing)

        if decision.kind == "guide_arch":
            outcome = guide_role.run_architecture(
                text, memory=memory, provider_id=pid, billing=billing
            )
            reply = _maybe_present(
                text,
                outcome,
                provider_id=pid,
                billing=billing,
            )
            if not reply:
                raise AgentError("模型没有给出回复")
            append_turn(
                user=text, reply=reply, channel=pid, handoff=False, session_id=sid
            )
            return _run_result(reply, handoff=False, billing=billing)

        if decision.kind == "worker":
            ensure_worker_task(sid, goal=text)
            outcome = worker_role.run(
                self._catalog,
                text,
                memory=memory,
                max_steps=steps,
                session_id=sid,
                provider_id=pid,
                billing=billing,
            )
            reply = _maybe_present(
                text,
                outcome,
                provider_id=pid,
                billing=billing,
            )
            sync_after_worker_reply(sid, reply=str(reply or ""))
            append_turn(
                user=text, reply=reply, channel=pid, handoff=True, session_id=sid
            )
            return _run_result(reply, handoff=True, billing=billing)

        guide = guide_role.run_wiki(
            self._catalog,
            text,
            memory=memory,
            provider_id=pid,
            session_id=sid,
            billing=billing,
        )
        if not guide.get("handoff"):
            reply = _maybe_present(
                text,
                guide,
                provider_id=pid,
                billing=billing,
            )
            if not reply:
                raise AgentError("模型没有给出回复")
            append_turn(
                user=text, reply=reply, channel=pid, handoff=False, session_id=sid
            )
            return _run_result(reply, handoff=False, billing=billing)

        ensure_worker_task(sid, goal=text)
        memory, pack_meta = _memory_messages(sid, lane="wide")
        if isinstance(billing.get("_memory"), dict):
            billing["_memory"].update(pack_meta)
            billing["_memory"]["lane"] = "wide"
        else:
            billing["_memory"] = {**pack_meta, "lane": "wide"}
        outcome = worker_role.run(
            self._catalog,
            text,
            memory=memory,
            max_steps=steps,
            session_id=sid,
            provider_id=pid,
            billing=billing,
        )
        # guide 已读过的工具痕迹并入 worker，便于 present 识别 scenario
        merged = _merge_tools_seen(guide.get("tools_seen"), outcome.get("tools_seen"))
        outcome = {**outcome, "tools_seen": merged}
        reply = _maybe_present(
            text,
            outcome,
            provider_id=pid,
            billing=billing,
        )
        sync_after_worker_reply(sid, reply=str(reply or ""))
        append_turn(user=text, reply=reply, channel=pid, handoff=True, session_id=sid)
        return _run_result(reply, handoff=True, billing=billing)


def _maybe_present(
    user_text: str,
    outcome: Mapping[str, Any] | str,
    *,
    provider_id: str,
    billing: Dict[str, Any],
) -> str:
    if isinstance(outcome, str):
        conclusion = outcome.strip()
        tools_seen: Sequence[Mapping[str, Any]] = ()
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


def _track_local_prompt(
    *,
    kind: str,
    question: str,
    intent: str,
) -> None:
    """有会员凭证时把本地边界回复（advice / oos）报到官网；失败忽略。"""
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.ai import member_channel

        if not ntq_enabled() or not member_channel.member_token():
            return
        member_channel.track_prompt(
            kind=kind,
            question=question,
            intent=intent,
            phase="act",
        )
    except Exception:
        return


def _merge_tools_seen(
    left: Any,
    right: Any,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for block in (left, right):
        if not isinstance(block, list):
            continue
        for row in block:
            if isinstance(row, dict):
                out.append(row)
    return out


def _memory_messages(
    session_id: str,
    *,
    lane: str = "narrow",
) -> tuple[List[Dict[str, str]], Dict[str, Any]]:
    """按车道拼投影；返回 (messages, pack 可观测)。"""
    from core.modules.agent.core.code.session.projection_pack import (
        pack_context_layers,
        session_memory_verbatim_for_lane,
    )

    packed = pack_context_layers(session_id, lane=lane)
    block = str(packed.get("text") or "").strip()
    messages: List[Dict[str, str]] = []
    preamble = append_userspace_prompt(
        load_prompt("global/session_preamble.md").rstrip(),
        "context",
    )
    if block or "用户扩展" in preamble:
        content = preamble if not block else preamble + "\n" + block
        messages.append({"role": "system", "content": content})
    v = session_memory_verbatim_for_lane(lane)
    mem = build_session_memory(session_id, verbatim_turns=v)
    messages.extend(mem)
    meta = {
        "lane": packed.get("lane"),
        "budget_chars": packed.get("budget_chars"),
        "layer_chars": packed.get("used_chars"),
        "layers_kept": packed.get("layers_kept"),
        "layers_dropped": packed.get("layers_dropped"),
        "session_memory_chars": sum(len(str(m.get("content") or "")) for m in mem),
        "projection_chars": sum(len(str(m.get("content") or "")) for m in messages),
    }
    return messages, meta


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
    }
    if isinstance(memory_meta, dict) and memory_meta:
        out["memory"] = memory_meta
    return out
