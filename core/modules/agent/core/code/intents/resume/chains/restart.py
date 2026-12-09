"""resume/restart：清断点，handoff 同 intent 从头。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ResumeRestartChain(ChainStep):
    id: ClassVar[str] = "resume/restart"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        cand = dict(ctx.short.get("resume_candidate") or {})
        intent = str(cand.get("intent") or "work").strip() or "work"
        path = list(ctx.short.get("path") or []) + ["restart"]
        return StepResult(
            status="handoff",
            handoff_intent=intent,
            next=None,  # 对方 intent 入口自定
            summary=f"resume/restart → handoff {intent} (fresh)",
            short_patch={
                "path": path,
                "resume_mode": "restart",
                "visit_counts": {},  # 提示 loop 清 visit
                "next": None,
            },
        )
