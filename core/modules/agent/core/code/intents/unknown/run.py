"""unknown：无子 nav，直接固定回复。"""

from __future__ import annotations

from core.modules.agent.core.code.intents.unknown.chains.unclear import (
    UnknownUnclearChain,
)
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult

_CHAIN = UnknownUnclearChain()


def run(text: str, *, session_id: str) -> StepResult:
    return _CHAIN.run(StepContext(user_text=text, session_id=session_id))
