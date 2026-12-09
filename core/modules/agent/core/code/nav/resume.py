"""nav/resume：recover | next_step | unknown（私有 clarify）。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, Optional

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.intents.resume.candidates import (
    BRANCH_NEXT,
    BRANCH_RECOVER,
    BRANCH_UNKNOWN,
    pick_branch,
)

CHAIN_RECOVER = "resume/recover"
CHAIN_NEXT = "resume/next_step"
CHAIN_ASK = "resume/ask_clarify"


class ResumeNavStep(NavStep):
    id: ClassVar[str] = "nav/resume"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        task = ctx.extras.get("task")
        if not isinstance(task, dict):
            task = None
        clarifying = bool(
            ctx.short.get("resume_clarifying")
            or ctx.extras.get("resume_clarifying")
        )
        cand = pick_branch(task, ctx.short, clarifying=clarifying)
        patch: Dict[str, Any] = {
            "intent": "resume",
            "resume_branch": cand.branch,
            "resume_candidate": {
                "intent": cand.intent,
                "next_id": cand.next_id,
                "goal": cand.goal,
                "can_continue": cand.can_continue,
                "reason": cand.reason,
            },
        }
        if cand.branch == BRANCH_RECOVER:
            return StepResult(
                status="continue",
                next=CHAIN_RECOVER,
                summary="nav/resume → recover",
                short_patch=patch,
            )
        if cand.branch == BRANCH_NEXT:
            return StepResult(
                status="continue",
                next=CHAIN_NEXT,
                summary="nav/resume → next_step",
                short_patch=patch,
            )
        return StepResult(
            status="continue",
            next=CHAIN_ASK,
            summary="nav/resume → ask_clarify",
            short_patch=patch,
        )


def route(
    short: Optional[Dict[str, Any]] = None,
    *,
    text: str = "",
    task: Optional[Dict[str, Any]] = None,
) -> str:
    del text
    clarifying = bool((short or {}).get("resume_clarifying"))
    cand = pick_branch(task, short, clarifying=clarifying)
    if cand.branch == BRANCH_RECOVER:
        return CHAIN_RECOVER
    if cand.branch == BRANCH_NEXT:
        return CHAIN_NEXT
    return CHAIN_ASK
