"""resume/apologize：没法续 → 道歉并问下一步。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ResumeApologizeChain(ChainStep):
    id: ClassVar[str] = "resume/apologize"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        del ctx
        reply = (
            "抱歉，我这边没有可继续的断点。"
            "您可以直接说下一步想做什么（例如回测、扫市场、解读报告）。"
        )
        return StepResult(
            status="done",
            output=reply,
            summary="resume/apologize",
            short_patch={
                "intent": "resume",
                "status": "done",
                "path": ["apologize"],
                "resume_clarifying": False,
            },
        )
