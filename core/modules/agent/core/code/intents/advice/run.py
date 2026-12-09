"""advice intent 入口：local_scan → decide_search → (call | reply)。

``status=call`` 时交 loop 借用 search，接回 ``advice/reply``；本函数在未接线时
对 call 直接续跑 reply（search 链未实现前的诚实降级）。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.intents.advice.chains.decide_search import (
    AdviceDecideSearchChain,
)
from core.modules.agent.core.code.intents.advice.chains.local_scan import (
    AdviceLocalScanChain,
)
from core.modules.agent.core.code.intents.advice.chains.reply import AdviceReplyChain
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult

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
    """跑完 advice 主路径。``follow_call=False`` 时在 call 处停下（测接回契约）。"""
    short: Dict[str, Any] = {}
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short,
        extras=dict(extras or {}),
    )
    r1 = _LOCAL.run(ctx)
    short.update(r1.short_patch or {})
    ctx = StepContext(
        user_text=text,
        session_id=session_id,
        short=short,
        extras=ctx.extras,
    )
    r2 = _DECIDE.run(ctx)
    short.update(r2.short_patch or {})
    if r2.status == "call":
        if not follow_call:
            return r2
        # search chain 未实现：接回 reply（材料空），仍出邀请文案
        ctx = StepContext(
            user_text=text,
            session_id=session_id,
            short=short,
            extras=ctx.extras,
        )
        return _REPLY.run(ctx)
    if r2.status == "continue" and r2.next == "advice/reply":
        ctx = StepContext(
            user_text=text,
            session_id=session_id,
            short=short,
            extras=ctx.extras,
        )
        return _REPLY.run(ctx)
    return r2
