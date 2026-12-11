"""identity 入口：固定 intro，无工具。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.intents.identity.chains.intro import IdentityIntroChain
from core.modules.agent.core.infra.loop.types import StepContext, StepResult

_INTRO = IdentityIntroChain()


def run(
    text: str,
    *,
    session_id: str,
    extras: Optional[Dict[str, Any]] = None,
    short: Optional[Dict[str, Any]] = None,
) -> StepResult:
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=dict(short or {}),
        extras=dict(extras or {}),
    )
    return _INTRO.run(ctx)
