"""advice/reply — 固定邀请验证/扫描；call search 接回后也走这里。"""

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


class AdviceReplyChain(ChainStep):
    id: ClassVar[str] = "advice/reply"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or [])
        if "reply" not in path:
            path = path + ["reply"]
        reply = load_reply("invite").strip()
        idea = str(ctx.user_text or "").strip()
        patch = {
            "intent": "advice",
            "status": "done",
            "path": path,
        }
        if idea:
            patch["user_idea_draft"] = idea
        return StepResult(
            status="done",
            output=reply,
            summary="advice/reply",
            short_patch=patch,
        )
