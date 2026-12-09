"""unknown/unclear — 固定：说明不理解并请换说法。无工具、无 LLM。"""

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


class UnknownUnclearChain(ChainStep):
    id: ClassVar[str] = "unknown/unclear"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        del ctx
        try:
            reply = load_reply("unclear").strip()
        except Exception:
            reply = load_reply("unknown").strip()
        return StepResult(
            status="done",
            output=reply,
            summary="unknown/unclear",
            short_patch={
                "intent": "unknown",
                "status": "done",
                "path": ["unclear"],
            },
        )
