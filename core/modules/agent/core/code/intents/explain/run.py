"""explain 入口：nav → gather → decide → reply | guided | call search。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.explain.chains.decide import (
    ExplainDecideCodeChain,
    ExplainDecideConceptChain,
    ExplainDecideReportChain,
)
from core.modules.agent.core.code.intents.explain.chains.gather import (
    ExplainGatherCodeChain,
    ExplainGatherConceptChain,
    ExplainGatherReportChain,
)
from core.modules.agent.core.code.intents.explain.chains.guided_template import (
    ExplainGuidedTemplateChain,
)
from core.modules.agent.core.code.intents.explain.chains.reply import ExplainReplyChain
from core.modules.agent.core.code.infra.lab.chain_log import finish_and_log
from core.modules.agent.core.code.infra.loop.trace import begin_trace, run_traced
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.code.nav.explain import ExplainNavStep

_NAV = ExplainNavStep()
_GATHER = {
    "explain/gather_concept": ExplainGatherConceptChain(),
    "explain/gather_report": ExplainGatherReportChain(),
    "explain/gather_code": ExplainGatherCodeChain(),
}
_DECIDE = {
    "explain/decide_concept": ExplainDecideConceptChain(),
    "explain/decide_report": ExplainDecideReportChain(),
    "explain/decide_code": ExplainDecideCodeChain(),
}
_REPLY = ExplainReplyChain()
_GUIDED = ExplainGuidedTemplateChain()


def _finish(next_id: str, ctx: StepContext) -> StepResult:
    if next_id == "explain/guided_template":
        return run_traced(_GUIDED, ctx)
    return run_traced(_REPLY, ctx)


def run(
    text: str,
    *,
    session_id: str,
    extras: Optional[Dict[str, Any]] = None,
    follow_call: bool = True,
    billing: Optional[Dict[str, Any]] = None,
) -> StepResult:
    extras = dict(extras or {})
    begin_trace(text, session_id=session_id, intent="explain")
    short: Dict[str, Any] = {}
    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    nav_out = run_traced(_NAV, ctx)
    short.update(nav_out.short_patch or {})

    try:
        if nav_out.status == "handoff":
            return nav_out
        if nav_out.status == "call":
            if not follow_call:
                return nav_out
            ctx = StepContext(
                user_text=text, session_id=session_id, short=short, extras=extras
            )
            return _finish(nav_out.return_to or "explain/reply", ctx)

        gather = _GATHER.get(str(nav_out.next or ""))
        if gather is None:
            return nav_out
        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        g_out = run_traced(gather, ctx)
        short.update(g_out.short_patch or {})

        decide = _DECIDE.get(str(g_out.next or ""))
        if decide is None:
            return g_out
        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        d_out = run_traced(decide, ctx)
        short.update(d_out.short_patch or {})

        if d_out.status == "handoff":
            return d_out
        if d_out.status == "call":
            if not follow_call:
                return d_out
            ctx = StepContext(
                user_text=text, session_id=session_id, short=short, extras=extras
            )
            return _finish(d_out.return_to or "explain/reply", ctx)

        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        return _finish(str(d_out.next or "explain/reply"), ctx)
    finally:
        snap = finish_and_log(billing=billing)
        if snap:
            short["_chain_trace"] = snap
