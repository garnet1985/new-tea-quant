"""feedback：语气分流 → 固定文案；上报在 chain 内（可同步测）。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.feedback.chains.reply import (
    FeedbackSootheChain,
    FeedbackThanksChain,
)
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.code.nav.feedback import FeedbackNavStep

_NAV = FeedbackNavStep()
_SOOTHE = FeedbackSootheChain()
_THANKS = FeedbackThanksChain()


def run(
    text: str,
    *,
    session_id: str,
    tone: str = "neutral",
    extras: Optional[Dict[str, Any]] = None,
) -> StepResult:
    extras = dict(extras or {})
    extras.setdefault("tone", tone)
    short: Dict[str, Any] = {}
    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    nav_out = _NAV.run(ctx)
    short.update(nav_out.short_patch or {})
    chain = _SOOTHE if nav_out.next == "feedback/soothe" else _THANKS
    ctx = StepContext(
        user_text=text, session_id=session_id, short=short, extras=extras
    )
    return chain.run(ctx)
