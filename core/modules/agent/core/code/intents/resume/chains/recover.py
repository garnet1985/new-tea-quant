"""resume/recover：中断可续 → handoff；不够则有 goal 重启 / 否则道歉。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.intents.resume.candidates import short_has_goal


class ResumeRecoverChain(ChainStep):
    id: ClassVar[str] = "resume/recover"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        cand = dict(ctx.short.get("resume_candidate") or {})
        path = list(ctx.short.get("path") or []) + ["recover"]
        intent = str(cand.get("intent") or "work").strip() or "work"
        next_id = str(cand.get("next_id") or "").strip()
        can = bool(cand.get("can_continue"))

        # extras 可强制够/不够
        forced = ctx.extras.get("resume_enough")
        if forced is False:
            can = False
        elif forced is True:
            can = True

        if can and next_id:
            return StepResult(
                status="handoff",
                handoff_intent=intent,
                next=next_id,
                summary=f"resume/recover → handoff {intent}@{next_id}",
                short_patch={
                    "path": path,
                    "resume_mode": "continue_breakpoint",
                },
            )

        # 不够：有 short 目标 → 重启；否则道歉
        if short_has_goal(ctx.short) or str(cand.get("goal") or "").strip():
            return StepResult(
                status="continue",
                next="resume/restart",
                summary="resume/recover → restart",
                short_patch={"path": path, "resume_mode": "need_restart"},
            )
        return StepResult(
            status="continue",
            next="resume/apologize",
            summary="resume/recover → apologize",
            short_patch={"path": path, "resume_mode": "no_goal"},
        )
