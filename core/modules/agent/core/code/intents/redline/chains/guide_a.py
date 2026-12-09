"""redline/guide_a — 有意识要推荐：拒 + 引导想策略。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.intents.redline.classify import guide_key_for_a
from core.modules.agent.core.code.intents.redline.state import note_branch_a
from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class GuideAChain(ChainStep):
    id: ClassVar[str] = "redline/guide_a"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        count = note_branch_a(ctx.session_id)
        refuse = load_reply("redline_refuse").strip()
        guide = load_reply(guide_key_for_a(ctx.user_text)).strip()
        reply = "\n\n".join([refuse, guide])
        return StepResult(
            status="done",
            output=reply,
            summary="redline/guide_a",
            short_patch={
                "intent": "redline",
                "branch": "A",
                "a_count": count,
                "hard": False,
            },
        )
