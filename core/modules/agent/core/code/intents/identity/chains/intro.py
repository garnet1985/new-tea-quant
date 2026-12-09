"""identity/intro — 固定 whoiam，无工具、无 LLM、无子 nav。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class IdentityIntroChain(ChainStep):
    id: ClassVar[str] = "identity/intro"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        del ctx
        reply = load_reply("intro").strip()
        return StepResult(
            status="done",
            output=reply,
            summary="identity/intro",
            short_patch={"intent": "identity", "status": "done", "path": ["intro"]},
        )
