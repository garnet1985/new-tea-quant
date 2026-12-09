"""search/web_search — 外网检索；完成后 → reply。"""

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


class WebSearchChain(ChainStep):
    id: ClassVar[str] = "search/web_search"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["web_search", "read_url", "get_spot_quote"]}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["web_search"]
        # 工具未接：记下已走 web，材料可由 extras.web_hit 注入
        hit = ctx.extras.get("web_hit")
        patch = {
            "intent": "search",
            "path": path,
            "web_search": "done",
        }
        if hit is not None:
            patch["web_hit"] = hit
        return StepResult(
            status="continue",
            next=CHAIN_REPLY,
            summary="search/web_search → reply",
            short_patch=patch,
        )


TOOL_POLICY = WebSearchChain().tool_policy()
