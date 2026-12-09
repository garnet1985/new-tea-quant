"""search 入口：nav → local|web → decide? → reply。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.search.chains.decide_enough import (
    SearchDecideEnoughChain,
)
from core.modules.agent.core.code.intents.search.chains.local_lookup import (
    LocalLookupChain,
)
from core.modules.agent.core.code.intents.search.chains.reply import SearchReplyChain
from core.modules.agent.core.code.intents.search.chains.web_search import WebSearchChain
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.code.nav.search import SearchNavStep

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
) -> StepResult:
    extras = dict(extras or {})
    short: Dict[str, Any] = {}
    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    nav_out = _NAV.run(ctx)
    short.update(nav_out.short_patch or {})

    if nav_out.next == "search/web_search":
        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        w = _WEB.run(ctx)
        short.update(w.short_patch or {})
        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        return _REPLY.run(ctx)

    # in_app: local → decide → reply | web → reply
    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    loc = _LOCAL.run(ctx)
    short.update(loc.short_patch or {})
    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    dec = _DECIDE.run(ctx)
    short.update(dec.short_patch or {})

    if dec.next == "search/web_search":
        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        w = _WEB.run(ctx)
        short.update(w.short_patch or {})
        ctx = StepContext(
            user_text=text, session_id=session_id, short=short, extras=extras
        )
        return _REPLY.run(ctx)

    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    return _REPLY.run(ctx)
