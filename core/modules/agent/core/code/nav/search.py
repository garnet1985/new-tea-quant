"""nav/search：in_app → local；out_of_app → web_search。"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.intents.search.classify import (
    BRANCH_OUT,
    classify_branch,
)

CHAIN_LOCAL = "search/local_lookup"
CHAIN_WEB = "search/web_search"


class SearchNavStep(NavStep):
    id: ClassVar[str] = "nav/search"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        branch = classify_branch(ctx.user_text)
        if branch == BRANCH_OUT:
            return StepResult(
                status="continue",
                next=CHAIN_WEB,
                summary="nav/search → web_search (out_of_app)",
                short_patch={"intent": "search", "search_branch": branch},
            )
        return StepResult(
            status="continue",
            next=CHAIN_LOCAL,
            summary="nav/search → local_lookup (in_app)",
            short_patch={"intent": "search", "search_branch": branch},
        )


def route(short_or_text=None, *, text: str = "") -> str:
    """返回首条 chain id。``route(text)`` 或 ``route(short, text=…)``。"""
    if isinstance(short_or_text, str) and not text:
        text = short_or_text
    branch = classify_branch(str(text or ""))
    return CHAIN_WEB if branch == BRANCH_OUT else CHAIN_LOCAL
