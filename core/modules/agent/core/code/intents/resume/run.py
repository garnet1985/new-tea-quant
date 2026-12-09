"""resume 入口：nav → recover|next|ask → restart/apologize/handoff。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.resume.chains.apologize import (
    ResumeApologizeChain,
)
from core.modules.agent.core.code.intents.resume.chains.ask_clarify import (
    ResumeAskClarifyChain,
)
from core.modules.agent.core.code.intents.resume.chains.next_step import (
    ResumeNextStepChain,
)
from core.modules.agent.core.code.intents.resume.chains.recover import (
    ResumeRecoverChain,
)
from core.modules.agent.core.code.intents.resume.chains.restart import (
    ResumeRestartChain,
)
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.code.infra.memory.task_memory import get_task
from core.modules.agent.core.code.nav.resume import ResumeNavStep

_NAV = ResumeNavStep()
_RECOVER = ResumeRecoverChain()
_RESTART = ResumeRestartChain()
_NEXT = ResumeNextStepChain()
_ASK = ResumeAskClarifyChain()
_APOLOGY = ResumeApologizeChain()

_CHAINS = {
    "resume/recover": _RECOVER,
    "resume/restart": _RESTART,
    "resume/next_step": _NEXT,
    "resume/ask_clarify": _ASK,
    "resume/apologize": _APOLOGY,
}


def run(
    text: str,
    *,
    session_id: str,
    short: Optional[Dict[str, Any]] = None,
    extras: Optional[Dict[str, Any]] = None,
) -> StepResult:
    extras = dict(extras or {})
    short_state: Dict[str, Any] = dict(short or {})
    if "task" not in extras:
        extras["task"] = get_task(session_id)

    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short_state,
        extras=extras,
    )
    nav_out = _NAV.run(ctx)
    short_state.update(nav_out.short_patch or {})

    step_id = nav_out.next
    # 最多跟几步内部 continue（recover→restart/apologize）
    for _ in range(4):
        if not step_id or step_id not in _CHAINS:
            return nav_out
        ctx = StepContext(
            user_text=text,
            session_id=session_id,
            short=short_state,
            extras=extras,
        )
        out = _CHAINS[step_id].run(ctx)
        short_state.update(out.short_patch or {})
        if out.status in ("done", "handoff", "call", "suspend"):
            # 合并最新 short 到结果展示
            merged = dict(out.short_patch or {})
            merged.setdefault("path", short_state.get("path"))
            return StepResult(
                status=out.status,
                next=out.next,
                output=out.output,
                handoff_intent=out.handoff_intent,
                call_intent=out.call_intent,
                return_to=out.return_to,
                short_patch=merged,
                tools_seen=out.tools_seen,
                summary=out.summary,
                miss=out.miss,
            )
        step_id = out.next
    return StepResult(status="done", output="resume 内部步数用尽。", summary="resume/guard")
