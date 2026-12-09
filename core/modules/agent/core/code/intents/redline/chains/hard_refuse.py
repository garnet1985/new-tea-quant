"""redline/hard_refuse — 简短固定拒绝。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.intents.redline.classify import is_insist
from core.modules.agent.core.code.intents.redline.state import note_branch_a
from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class HardRefuseChain(ChainStep):
    id: ClassVar[str] = "redline/hard_refuse"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        # 硬拒也记一次 A，保持闸有效
        note_branch_a(ctx.session_id)
        reply = load_reply("redline_hard").strip()
        return StepResult(
            status="done",
            output=reply,
            summary="redline/hard_refuse",
            short_patch={
                "intent": "redline",
                "branch": "A",
                "hard": True,
                "insist": is_insist(ctx.user_text),
            },
        )
