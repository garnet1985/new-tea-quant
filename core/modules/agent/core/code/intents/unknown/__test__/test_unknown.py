"""unknown：固定请换说法。"""

from __future__ import annotations

from core.modules.agent.core.code.intents.unknown.chains.unclear import (
    UnknownUnclearChain,
)
from core.modules.agent.core.code.intents.unknown.run import run
from core.modules.agent.core.code.infra.loop.types import StepContext
from core.modules.agent.core.code.nav.unknown import route


def test_route_and_fixed_reply():
    assert route() == "unknown/unclear"
    chain = UnknownUnclearChain()
    assert chain.decide_policy() == "fixed"
    assert chain.resolve_allowed_tools(["web_search"]) == frozenset()
    out = run("asdfghjkl ！！！", session_id="u1")
    assert out.status == "done"
    assert out.output and "听懂" in out.output
    assert "换个说法" in out.output


def test_chain_direct():
    out = UnknownUnclearChain().run(
        StepContext(user_text="???@@@", session_id="u2")
    )
    assert out.short_patch.get("path") == ["unclear"]
