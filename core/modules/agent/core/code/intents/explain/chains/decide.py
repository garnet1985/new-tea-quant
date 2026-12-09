"""够不够：不够一律 call search（兜底），接回本支收束链。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

CHAIN_REPLY = "explain/reply"
CHAIN_GUIDED = "explain/guided_template"


class _DecideBase(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    enough_next: ClassVar[str]
    path_tag: ClassVar[str]

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        enough = bool(ctx.short.get("wiki_enough"))
        path = list(ctx.short.get("path") or []) + [self.path_tag]
        if enough:
            return StepResult(
                status="continue",
                next=self.enough_next,
                summary=f"{self.id} → {self.enough_next}",
                short_patch={"path": path, "wiki_enough": True},
            )
        return StepResult(
            status="call",
            call_intent="search",
            return_to=self.enough_next,
            summary=f"{self.id} → call search",
            short_patch={
                "path": path,
                "wiki_enough": False,
                "need_search": True,
            },
        )


class ExplainDecideConceptChain(_DecideBase):
    id: ClassVar[str] = "explain/decide_concept"
    enough_next: ClassVar[str] = CHAIN_REPLY
    path_tag: ClassVar[str] = "decide_concept"


class ExplainDecideReportChain(_DecideBase):
    id: ClassVar[str] = "explain/decide_report"
    enough_next: ClassVar[str] = CHAIN_GUIDED
    path_tag: ClassVar[str] = "decide_report"


class ExplainDecideCodeChain(_DecideBase):
    id: ClassVar[str] = "explain/decide_code"
    enough_next: ClassVar[str] = CHAIN_REPLY
    path_tag: ClassVar[str] = "decide_code"
