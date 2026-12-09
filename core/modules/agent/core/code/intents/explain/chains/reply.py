"""explain/reply — 概念/代码/external 接回后的解释回复。"""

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


class ExplainReplyChain(ChainStep):
    id: ClassVar[str] = "explain/reply"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["reply"]
        draft = str(ctx.extras.get("explain_draft") or "").strip()
        if not draft:
            try:
                draft = load_reply("explain_stub").strip()
            except Exception:
                draft = (
                    "这块我可以按产品文档帮您讲清楚。"
                    "更细的用法或报告解读，您可以再具体问一句。"
                )
        return StepResult(
            status="done",
            output=draft,
            summary="explain/reply",
            short_patch={"intent": "explain", "status": "done", "path": path},
        )
