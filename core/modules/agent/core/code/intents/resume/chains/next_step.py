"""resume/next_step：计划下一步 → handoff。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ResumeNextStepChain(ChainStep):
    id: ClassVar[str] = "resume/next_step"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        cand = dict(ctx.short.get("resume_candidate") or {})
        intent = str(cand.get("intent") or "work").strip() or "work"
        next_id = str(cand.get("next_id") or "").strip() or None
        path = list(ctx.short.get("path") or []) + ["next_step"]
        return StepResult(
            status="handoff",
            handoff_intent=intent,
            next=next_id,
            summary=f"resume/next_step → handoff {intent}",
            short_patch={"path": path, "resume_mode": "next_step"},
        )
