"""redline intent 入口：nav → chain → output。"""

from __future__ import annotations

from core.modules.agent.core.code.intents.redline.chains.guide_a import GuideAChain
from core.modules.agent.core.code.intents.redline.chains.guide_b import GuideBChain
from core.modules.agent.core.code.intents.redline.chains.hard_refuse import HardRefuseChain
from core.modules.agent.core.code.nav.redline import (
    CHAIN_GUIDE_A,
    CHAIN_GUIDE_B,
    CHAIN_HARD,
    route,
)
from core.modules.agent.core.code.infra.loop.types import StepContext, StepResult

_CHAINS = {
    CHAIN_HARD: HardRefuseChain(),
    CHAIN_GUIDE_A: GuideAChain(),
    CHAIN_GUIDE_B: GuideBChain(),
}


def run(text: str, *, session_id: str) -> StepResult:
    chain_id = route(text, session_id=session_id)
    chain = _CHAINS[chain_id]
    ctx = StepContext(user_text=text, session_id=session_id)
    return chain.run(ctx)
