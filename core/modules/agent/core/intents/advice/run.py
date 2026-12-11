"""advice intent 入口：local_scan → decide_search → (call search | reply)。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.intents.advice.chains.decide_search import (
    AdviceDecideSearchChain,
)
from core.modules.agent.core.intents.advice.chains.local_scan import (
    AdviceLocalScanChain,
)
from core.modules.agent.core.intents.advice.chains.reply import AdviceReplyChain
from core.modules.agent.core.infra.loop.types import StepContext, StepResult

_LOCAL = AdviceLocalScanChain()
_DECIDE = AdviceDecideSearchChain()
_REPLY = AdviceReplyChain()


def run(
    text: str,
    *,
    session_id: str,
    extras: Optional[Dict[str, Any]] = None,
    follow_call: bool = True,
) -> StepResult:
    """跑完 advice 主路径。``follow_call=False`` 时在 call 处停下。"""
    short: Dict[str, Any] = {}
    extras = dict(extras or {})
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short,
        extras=extras,
    )
    r1 = _LOCAL.run(ctx)
    short.update(r1.short_patch or {})
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short,
        extras=extras,
    )
    r2 = _DECIDE.run(ctx)
    short.update(r2.short_patch or {})
    if r2.status == "call":
        if not follow_call:
            return r2
        from core.modules.agent.core.intents.search.run import run as search_run

        search_out = search_run(text, session_id=session_id, extras=extras)
        short.update(search_out.short_patch or {})
        if search_out.output:
            short["search_materials"] = search_out.output
        ctx = StepContext(
            user_text=text,
            session_id=session_id,
            short=short,
            extras=extras,
        )
        return _REPLY.run(ctx)
    if r2.status == "continue" and r2.next == "advice/reply":
        ctx = StepContext(
            user_text=text,
            session_id=session_id,
            short=short,
            extras=extras,
        )
        return _REPLY.run(ctx)
    return r2
