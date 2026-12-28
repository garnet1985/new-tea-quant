"""Step ABC：nav / chain 必要共性。"""

from __future__ import annotations

from typing import ClassVar, Mapping


from core.modules.agent.core.infra.loop.step import ChainStep, NavStep, Step
from core.modules.agent.core.infra.loop.types import StepContext, StepKind, StepResult
from core.modules.agent.core.nav.root_step import RootNavStep
from core.modules.agent.core.intents.search.chains.web_search import WebSearchChain


def test_nav_and_chain_are_steps():
    assert issubclass(NavStep, Step)
    assert issubclass(ChainStep, Step)
    assert RootNavStep.kind == "nav"
    assert WebSearchChain.kind == "chain"


def test_chain_requires_tool_policy_and_resolves():
    chain = WebSearchChain()
    allowed = chain.resolve_allowed_tools(
        ["web_search", "read_url", "write_file"]
    )
    assert allowed == frozenset({"web_search", "read_url"})


def test_nav_has_no_tools():
    assert RootNavStep().resolve_allowed_tools(["web_search"]) == frozenset()


def test_web_search_chain_continues_to_reply():
    out = WebSearchChain().run(
        StepContext(
            user_text="q",
            session_id="default",
            extras={"web_hit": {"text": "stub web hit"}},
        )
    )
    assert out.status == "continue" and out.next == "search/reply"


def test_custom_nav_step_shape():
    class DemoNav(NavStep):
        id: ClassVar[str] = "nav/demo"
        kind: ClassVar[StepKind] = "nav"

        def run(self, ctx: StepContext) -> StepResult:
            return StepResult(status="continue", next="search/local_lookup")

    out = DemoNav().run(StepContext(user_text="x", session_id="s"))
    assert out.status == "continue" and out.next == "search/local_lookup"


def test_chain_undeclared_tools_empty():
    class EmptyChain(ChainStep):
        id: ClassVar[str] = "x/empty"
        kind: ClassVar[StepKind] = "chain"

        def tool_policy(self) -> Mapping[str, object]:
            return {}

        def run(self, ctx: StepContext) -> StepResult:
            return StepResult(status="done")

    assert EmptyChain().resolve_allowed_tools(["a", "b"]) == frozenset()
