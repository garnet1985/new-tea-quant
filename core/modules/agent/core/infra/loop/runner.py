"""主循环：nav/root → queue 上各 intent.run → 拼装输出。

call/handoff 优先由各 intent.run（``follow_call``）内部消化；若仍冒泡，
本层按 DEC-14 硬顶再调度一次。
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from core.modules.agent.core.infra.lab.chain_log import finish_and_log
from core.modules.agent.core.infra.loop.guards import (
    patch_after_transition,
    validate_transition,
)
from core.modules.agent.core.infra.loop.trace import begin_trace, snapshot_trace
from core.modules.agent.core.infra.loop.types import (
    HANDOFF_HOPS_MAX,
    StepContext,
    StepResult,
)
from core.modules.agent.core.nav.root_step import RootNavStep
from core.modules.agent.core.policy.conf import PRODUCT_PROVIDER_ID
from core.modules.agent.core.tools.tool_catalog import ToolCatalog

_IntentRunner = Callable[..., StepResult]

_ROOT = RootNavStep()
_MAX_QUEUE = 8


def _intent_runners() -> Dict[str, _IntentRunner]:
    from core.modules.agent.core.intents.advice.run import run as advice_run
    from core.modules.agent.core.intents.chat.run import run as chat_run
    from core.modules.agent.core.intents.explain.run import run as explain_run
    from core.modules.agent.core.intents.feedback.run import run as feedback_run
    from core.modules.agent.core.intents.identity.run import run as identity_run
    from core.modules.agent.core.intents.redline.run import run as redline_run
    from core.modules.agent.core.intents.resume.run import run as resume_run
    from core.modules.agent.core.intents.search.run import run as search_run
    from core.modules.agent.core.intents.unknown.run import run as unknown_run
    from core.modules.agent.core.intents.work.run import run as work_run

    return {
        "advice": advice_run,
        "chat": chat_run,
        "explain": explain_run,
        "feedback": feedback_run,
        "identity": identity_run,
        "redline": redline_run,
        "resume": resume_run,
        "search": search_run,
        "unknown": unknown_run,
        "work": work_run,
    }


def _call_intent(
    name: str,
    *,
    text: str,
    session_id: str,
    provider_id: str,
    billing: Optional[Dict[str, Any]],
    extras: Dict[str, Any],
    short: Dict[str, Any],
    tone: str = "neutral",
) -> StepResult:
    runners = _intent_runners()
    fn = runners.get(name) or runners["unknown"]
    kwargs: Dict[str, Any] = {
        "session_id": session_id,
    }
    # 各 intent.run 签名略异：按名补参
    if name in {"explain", "advice", "search", "work", "chat", "identity", "resume"}:
        kwargs["extras"] = extras
    if name in {"work", "chat", "identity", "resume"}:
        kwargs["short"] = short
    if name in {"explain", "work", "search", "chat"} and billing is not None:
        kwargs["billing"] = billing
    if name in {"work", "explain", "search", "chat"}:
        kwargs["provider_id"] = provider_id
    if name == "feedback":
        kwargs["tone"] = tone
        kwargs["extras"] = extras
    return fn(text, **kwargs)


def run_until_output(
    *,
    user_text: str,
    session_id: str,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
    extras: Optional[Dict[str, Any]] = None,
) -> StepResult:
    """顶层一轮：root 选 queue → 依次跑 intent → 合并 output。"""
    pid = str(provider_id or PRODUCT_PROVIDER_ID).strip() or PRODUCT_PROVIDER_ID
    extras_map: Dict[str, Any] = dict(extras or {})
    extras_map.setdefault("catalog", ToolCatalog())
    billing_map = dict(billing or {})
    short: Dict[str, Any] = {"intent_visited": [], "handoff_hops": 0}
    begin_trace(user_text, session_id=session_id, intent="root")

    try:
        root_ctx = StepContext(
            user_text=user_text,
            session_id=session_id,
            provider_id=pid,
            short=short,
            billing=billing_map,
            extras=extras_map,
        )
        root_out = _ROOT.run(root_ctx)
        short.update(root_out.short_patch or {})
        if root_out.status == "done" and str(root_out.output or "").strip():
            return root_out
        queue: List[str] = list(short.get("root_queue") or [])
        if not queue:
            queue = [str(short.get("root_kind") or "unknown")]
        queue = queue[:_MAX_QUEUE]
        tone = str(short.get("tone") or "neutral")

        chunks: List[str] = []
        last = root_out
        i = 0
        hops = 0
        while i < len(queue) and hops < _MAX_QUEUE + HANDOFF_HOPS_MAX + 2:
            hops += 1
            intent = str(queue[i] or "").strip() or "unknown"
            short["intent"] = intent
            last = _call_intent(
                intent,
                text=user_text,
                session_id=session_id,
                provider_id=pid,
                billing=billing_map,
                extras=extras_map,
                short=short,
                tone=tone,
            )
            short.update(last.short_patch or {})

            if last.status == "call" and last.call_intent:
                ok, reason = validate_transition(
                    last, short=short, current_intent=intent
                )
                if not ok:
                    last = StepResult(
                        status="done",
                        output=last.output
                        or f"（call 被闸：{reason}）",
                        summary=f"runner blocked call: {reason}",
                        short_patch=dict(short),
                    )
                    break
                patch = patch_after_transition(
                    last, short=short, current_intent=intent
                )
                short.update(patch)
                callee = str(last.call_intent)
                ret = last.return_to
                borrowed = _call_intent(
                    callee,
                    text=user_text,
                    session_id=session_id,
                    provider_id=pid,
                    billing=billing_map,
                    extras=extras_map,
                    short=short,
                    tone=tone,
                )
                short.update(borrowed.short_patch or {})
                if borrowed.output:
                    short["search_materials"] = borrowed.output
                # 接回：多数 intent 已自处理；冒泡 call 时只记材料，继续 queue
                if ret:
                    short["return_to"] = ret
                if borrowed.output:
                    chunks.append(str(borrowed.output).strip())
                i += 1
                continue

            if last.status == "handoff" and last.handoff_intent:
                ok, reason = validate_transition(
                    last, short=short, current_intent=intent
                )
                if not ok:
                    last = StepResult(
                        status="done",
                        output=last.output
                        or f"（handoff 被闸：{reason}）",
                        summary=f"runner blocked handoff: {reason}",
                        short_patch=dict(short),
                    )
                    break
                patch = patch_after_transition(
                    last, short=short, current_intent=intent
                )
                short.update(patch)
                queue = [str(last.handoff_intent)]
                i = 0
                continue

            if last.output:
                chunks.append(str(last.output).strip())
            if last.status == "suspend":
                break
            i += 1

        joined = "\n\n".join(c for c in chunks if c).strip()
        status = last.status if last.status in {"done", "suspend"} else "done"
        out = StepResult(
            status=status,  # type: ignore[arg-type]
            output=joined or last.output,
            summary=last.summary or "runner",
            short_patch={
                **short,
                "root_queue": list(short.get("root_queue") or queue),
                "status": status,
            },
            tools_seen=list(last.tools_seen or []),
        )
        return out
    finally:
        snap = finish_and_log(billing=billing_map)
        if snap:
            short["_chain_trace"] = snap
        else:
            tr = snapshot_trace()
            if tr:
                short["_chain_trace"] = tr


def run_turn(
    content: str,
    *,
    session_id: str,
    provider_id: Optional[str] = None,
    billing: Optional[Dict[str, Any]] = None,
    extras: Optional[Dict[str, Any]] = None,
) -> Tuple[StepResult, Dict[str, Any]]:
    """给 runtime 用：返回 StepResult + 简单应答 dict。"""
    result = run_until_output(
        user_text=content,
        session_id=session_id,
        provider_id=str(provider_id or PRODUCT_PROVIDER_ID),
        billing=billing,
        extras=extras,
    )
    payload = {
        "ok": True,
        "status": result.status,
        "reply": result.output or "",
        "summary": result.summary,
        "short": dict(result.short_patch or {}),
    }
    return result, payload
