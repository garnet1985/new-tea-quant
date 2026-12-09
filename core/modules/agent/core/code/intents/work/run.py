"""work 入口：nav → 支路 chain（可 work 内 continue 借用数据）。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.work.chains.entry import get_entry
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.code.nav.work import WorkNavStep

_NAV = WorkNavStep()
_MAX_HOPS = 6


def run(
    text: str,
    *,
    session_id: str,
    extras: Optional[Dict[str, Any]] = None,
    short: Optional[Dict[str, Any]] = None,
) -> StepResult:
    extras = dict(extras or {})
    state: Dict[str, Any] = dict(short or {})
    ctx = StepContext(
        user_text=text, session_id=session_id, short=state, extras=extras
    )
    nav_out = _NAV.run(ctx)
    state.update(nav_out.short_patch or {})
    next_id = str(nav_out.next or "")
    last = nav_out

    for _ in range(_MAX_HOPS):
        chain = get_entry(next_id)
        if chain is None:
            return last
        ctx = StepContext(
            user_text=text, session_id=session_id, short=state, extras=extras
        )
        last = chain.run(ctx)
        state.update(last.short_patch or {})
        if last.status != "continue" or not last.next:
            return last
        next_id = str(last.next)
    return last
