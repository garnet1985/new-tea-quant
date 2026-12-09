"""redline/guide_b — 无意识/其他帮助：拒 + 正确问法；清 A 计数。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.intents.redline.state import note_branch_b
from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class GuideBChain(ChainStep):
    id: ClassVar[str] = "redline/guide_b"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        note_branch_b(ctx.session_id)
        refuse = load_reply("redline_refuse").strip()
        guide = load_reply("redline_guide_novice").strip()
        reply = "\n\n".join([refuse, guide])
        return StepResult(
            status="done",
            output=reply,
            summary="redline/guide_b",
            short_patch={
                "intent": "redline",
                "branch": "B",
                "a_count": 0,
                "hard": False,
            },
        )
