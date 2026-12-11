"""Executor 共用：模型补全与本轮猫粮记账。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.infra.ai import AiChannel
from core.infra.ai.contracts import AiError, CompleteResult
from core.modules.agent.contracts import AgentError
from core.modules.agent.core.policy.conf import (
    ASK_DEFAULT_MAX_TOKENS,
    ASK_TEMPERATURE,
    PRODUCT_PROVIDER_ID,
)
from core.modules.agent.core.infra.llm.llm_trace import (
    note_llm_step,
    summarize_llm_trace,
)
from core.modules.agent.core.infra.llm.turn_context import get_turn_id


def complete_result(
    messages: Sequence[Mapping[str, str]],
    *,
    provider_id: str,
    max_tokens: int = ASK_DEFAULT_MAX_TOKENS,
    temperature: float = ASK_TEMPERATURE,
    timeout_seconds: Optional[float] = None,
    extra_body: Optional[Dict[str, Any]] = None,
) -> CompleteResult:
    """按 Provider 选通道：``ntq`` → 官网会员；其它 → 本机 ``infra.ai``。"""
    pid = str(provider_id or "").strip()
    try:
        if pid == PRODUCT_PROVIDER_ID:
            try:
                from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
                from userspace.modules.ntq_external.ai import member_channel
            except ImportError:
                raise AgentError(
                    "官网会员 AI 通道不可用，请改用自备 Provider"
                ) from None
            if not ntq_enabled():
                raise AgentError(
                    "官网会员 AI 通道已关闭，请改用自备 Provider 或在设置中启用模块"
                )
            return member_channel.complete(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
                timeout_seconds=timeout_seconds,
                extra_body=extra_body,
            )
        return AiChannel.complete(
            list(messages),
            provider_id=pid or None,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout_seconds=timeout_seconds,
            extra_body=extra_body,
        )
    except AiError as exc:
        raise AgentError(str(exc)) from None


def ask(
    messages: List[Dict[str, str]],
    *,
    provider_id: str,
    max_tokens: int = ASK_DEFAULT_MAX_TOKENS,
    timeout_seconds: Optional[float] = None,
    extra_body: Optional[Dict[str, Any]] = None,
    ntq_phase: str = "",
    ntq_intent: Optional[str] = None,
    trace_intent: Optional[str] = None,
    billing: Optional[Dict[str, Any]] = None,
) -> str:
    """``trace_intent``：仅写入本地 llm_trace（如 compact 走 navigate 协议但仍要标名）。"""
    try:
        from core.modules.agent.core.turn_jobs import note_llm_progress

        note_llm_progress(
            str(ntq_intent or trace_intent or ""), str(ntq_phase or "")
        )
    except Exception:
        pass
    body = dict(extra_body or {})
    if provider_id == PRODUCT_PROVIDER_ID:
        phase = str(ntq_phase or "").strip().lower()
        if phase not in {"navigate", "act"}:
            raise AgentError("ntq 请求必须声明 ntq.phase=navigate|act")
        intent = None if phase == "navigate" else (
            str(ntq_intent).strip() if ntq_intent is not None else ""
        )
        if phase == "act" and not intent:
            intent = "explain"
        ntq: Dict[str, Any] = {
            "phase": phase,
            "intent": intent,
        }
        turn_id = _resolve_turn_id(billing)
        if turn_id:
            ntq["turn_id"] = turn_id
        body["ntq"] = ntq
    result = complete_result(
        messages,
        provider_id=provider_id,
        max_tokens=max_tokens,
        temperature=ASK_TEMPERATURE,
        timeout_seconds=timeout_seconds,
        extra_body=body or None,
    )
    accumulate_billing(billing, result.ntq if isinstance(result.ntq, dict) else None)
    phase_log = str(ntq_phase or "").strip().lower() or "local"
    if trace_intent is not None:
        intent_log = str(trace_intent).strip()
    else:
        intent_log = str(ntq_intent or "").strip() if ntq_intent is not None else ""
        if provider_id == PRODUCT_PROVIDER_ID and phase_log == "act" and not intent_log:
            intent_log = "explain"
    note_llm_step(
        billing,
        phase=phase_log,
        intent=intent_log,
        messages=messages,
        reply=result.reply,
        usage=result.usage if isinstance(result.usage, dict) else None,
        ntq=result.ntq if isinstance(result.ntq, dict) else None,
        model=str(result.model or ""),
        provider_id=str(result.provider_id or provider_id or ""),
    )
    return result.reply


def note_ask(
    billing: Optional[Dict[str, Any]],
    *,
    phase: str,
    intent: str = "",
    messages: Sequence[Mapping[str, Any]] | None = None,
    reply: str = "",
    usage: Mapping[str, Any] | None = None,
    ntq: Mapping[str, Any] | None = None,
    model: str = "",
    provider_id: str = "",
) -> None:
    """兼容旧名：记一步 LLM 轨迹（含 UI 进度——complete_result 路径也走这里）。"""
    try:
        from core.modules.agent.core.turn_jobs import note_llm_progress

        note_llm_progress(str(intent or ""), str(phase or ""))
    except Exception:
        pass
    note_llm_step(
        billing,
        phase=phase,
        intent=intent,
        messages=messages,
        reply=reply,
        usage=usage,
        ntq=ntq,
        model=model,
        provider_id=provider_id,
    )


def llm_trace(billing: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """本轮补全分项汇总（开发/诊断）。"""
    return summarize_llm_trace(billing)


def _resolve_turn_id(billing: Optional[Dict[str, Any]]) -> str:
    if isinstance(billing, dict):
        tid = str(billing.get("turn_id") or "").strip()
        if tid:
            return tid
    return get_turn_id()


def accumulate_billing(
    billing: Optional[Dict[str, Any]],
    ntq: Optional[Dict[str, Any]],
) -> None:
    """Billing tracker：累加本轮 catfood_spent，刷新 balance 快照。

    有 turn_id 时官网按 hold 预扣；最终以 settle/abort 覆盖总额。
    """
    if billing is None or not isinstance(ntq, dict):
        return
    try:
        spent = max(0.0, float(ntq.get("catfood_spent") or 0))
    except (TypeError, ValueError):
        spent = 0.0
    billing["catfood_spent"] = round(float(billing.get("catfood_spent") or 0) + spent, 2)
    for key in ("balance", "catfood"):
        if ntq.get(key) is None:
            continue
        try:
            billing["balance"] = round(max(0.0, float(ntq.get(key))), 2)
        except (TypeError, ValueError):
            pass


def apply_turn_settlement(
    billing: Optional[Dict[str, Any]],
    snapshot: Optional[Mapping[str, Any]],
    *,
    aborted: bool = False,
) -> None:
    """用 settle/abort 回包覆盖气泡总额。"""
    if billing is None:
        return
    if aborted or not isinstance(snapshot, Mapping) or not snapshot.get("ok"):
        billing["catfood_spent"] = 0.0
        if isinstance(snapshot, Mapping):
            for key in ("balance", "catfood"):
                if snapshot.get(key) is None:
                    continue
                try:
                    billing["balance"] = round(max(0.0, float(snapshot.get(key))), 2)
                except (TypeError, ValueError):
                    pass
        return
    try:
        billing["catfood_spent"] = round(max(0.0, float(snapshot.get("catfood_spent") or 0)), 2)
    except (TypeError, ValueError):
        billing["catfood_spent"] = 0.0
    for key in ("balance", "catfood"):
        if snapshot.get(key) is None:
            continue
        try:
            billing["balance"] = round(max(0.0, float(snapshot.get(key))), 2)
        except (TypeError, ValueError):
            pass
