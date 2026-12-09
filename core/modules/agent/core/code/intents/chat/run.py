"""chat：连续/有话题 → 陪聊；首次寒暄 → 导回 NTQ。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.chat.chains.companion import (
    ChatCompanionChain,
)
from core.modules.agent.core.code.intents.chat.chains.guide_ntq import (
    ChatGuideNtqChain,
)
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult
from core.modules.agent.core.code.nav.chat import ChatNavStep

_NAV = ChatNavStep()
_COMP = ChatCompanionChain()
_GUIDE = ChatGuideNtqChain()


def run(
    text: str,
    *,
    session_id: str,
    short: Optional[Dict[str, Any]] = None,
    extras: Optional[Dict[str, Any]] = None,
) -> StepResult:
    extras = dict(extras or {})
    short_state: Dict[str, Any] = dict(short or {})
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short_state,
        extras=extras,
    )
    nav_out = _NAV.run(ctx)
    short_state.update(nav_out.short_patch or {})
    chain = _COMP if nav_out.next == "chat/companion" else _GUIDE
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short_state,
        extras=extras,
    )
    return chain.run(ctx)
