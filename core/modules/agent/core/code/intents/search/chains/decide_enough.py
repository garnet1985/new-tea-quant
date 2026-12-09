"""search/decide_enough — 本地信息够？够 → reply；不够 → web_search。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

CHAIN_REPLY = "search/reply"
CHAIN_WEB = "search/web_search"


class SearchDecideEnoughChain(ChainStep):
    id: ClassVar[str] = "search/decide_enough"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        enough = bool(ctx.short.get("local_enough"))
        path = list(ctx.short.get("path") or []) + ["decide_enough"]
        if enough:
            return StepResult(
                status="continue",
                next=CHAIN_REPLY,
                summary="search/decide_enough → reply",
                short_patch={"path": path, "local_enough": True},
            )
        return StepResult(
            status="continue",
            next=CHAIN_WEB,
            summary="search/decide_enough → web_search",
            short_patch={"path": path, "local_enough": False},
        )
