"""work 入口：nav → 支路 chain（可 work 内 continue 借用数据）。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.intents.work.chains.entry import get_entry
from core.modules.agent.core.intents.work.confirm import inject_confirm_extras
from core.modules.agent.core.infra.lab.chain_log import finish_and_log
from core.modules.agent.core.infra.loop.trace import begin_trace, run_traced
from core.modules.agent.core.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.nav.work import WorkNavStep

_NAV = WorkNavStep()
_MAX_HOPS = 6


def run(
    text: str,
    *,
    session_id: str,
    extras: Optional[Dict[str, Any]] = None,
    short: Optional[Dict[str, Any]] = None,
    billing: Optional[Dict[str, Any]] = None,
    provider_id: str = "",
) -> StepResult:
    from core.modules.agent.core.infra.loop.trace import get_trace, snapshot_trace

    owned = get_trace() is None
    begin_trace(text, session_id=session_id, intent="work")
    state: Dict[str, Any] = dict(short or {})
    bill = billing if isinstance(billing, dict) else None
    pid = str(provider_id or "").strip()
    extras = inject_confirm_extras(
        dict(extras or {}),
        session_id=session_id,
        text=text,
        provider_id=pid,
        billing=bill,
    )
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        provider_id=pid,
        short=state,
        billing=bill,
        extras=extras,
    )
    nav_out = run_traced(_NAV, ctx)
    state.update(nav_out.short_patch or {})
    next_id = str(nav_out.next or "")
    last = nav_out

    try:
        for _ in range(_MAX_HOPS):
            chain = get_entry(next_id)
            if chain is None:
                return last
            ctx = StepContext(
                user_text=text,
                session_id=session_id,
                provider_id=pid,
                short=state,
                billing=bill,
                extras=extras,
            )
            last = run_traced(chain, ctx)
            state.update(last.short_patch or {})
            if last.status != "continue" or not last.next:
                return last
            next_id = str(last.next)
        return last
    finally:
        if owned:
            snap = finish_and_log(billing=bill)
        else:
            snap = snapshot_trace()
            if isinstance(bill, dict) and snap:
                bill["_chain_trace"] = snap
        if snap:
            state["_chain_trace"] = snap
