"""search 入口：nav → local|web → decide? → reply。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.intents.search.chains.decide_enough import (
    SearchDecideEnoughChain,
)
from core.modules.agent.core.intents.search.chains.local_lookup import (
    LocalLookupChain,
)
from core.modules.agent.core.intents.search.chains.reply import SearchReplyChain
from core.modules.agent.core.intents.search.chains.web_search import WebSearchChain
from core.modules.agent.core.infra.loop.trace import begin_trace, run_traced
from core.modules.agent.core.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.nav.search import SearchNavStep

_NAV = SearchNavStep()
_LOCAL = LocalLookupChain()
_DECIDE = SearchDecideEnoughChain()
_WEB = WebSearchChain()
_REPLY = SearchReplyChain()


def run(
    text: str,
    *,
    session_id: str,
    extras: Optional[Dict[str, Any]] = None,
    billing: Optional[Dict[str, Any]] = None,
    provider_id: str = "",
) -> StepResult:
    extras = dict(extras or {})
    owned_trace = begin_trace(text, session_id=session_id, intent="search")
    del owned_trace  # begin_trace 嵌套时复用 runner 缓冲
    short: Dict[str, Any] = {}
    pid = str(provider_id or "").strip()
    bill = billing if isinstance(billing, dict) else None

    def _ctx() -> StepContext:
        return StepContext(
            user_text=text,
            session_id=session_id,
            provider_id=pid,
            short=short,
            billing=bill,
            extras=extras,
        )

    nav_out = run_traced(_NAV, _ctx())
    short.update(nav_out.short_patch or {})

    if nav_out.next == "search/web_search":
        w = run_traced(_WEB, _ctx())
        short.update(w.short_patch or {})
        return run_traced(_REPLY, _ctx())

    loc = run_traced(_LOCAL, _ctx())
    short.update(loc.short_patch or {})
    dec = run_traced(_DECIDE, _ctx())
    short.update(dec.short_patch or {})

    if dec.next == "search/web_search":
        w = run_traced(_WEB, _ctx())
        short.update(w.short_patch or {})
        return run_traced(_REPLY, _ctx())

    return run_traced(_REPLY, _ctx())
