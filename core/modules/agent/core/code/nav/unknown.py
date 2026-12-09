"""nav/unknown：无分支，直达 unclear。"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

CHAIN = "unknown/unclear"


class UnknownNavStep(NavStep):
    id: ClassVar[str] = "nav/unknown"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def run(self, ctx: StepContext) -> StepResult:
        del ctx
        return StepResult(
            status="continue",
            next=CHAIN,
            summary="nav/unknown → unclear",
            short_patch={"intent": "unknown"},
        )


def route(_text: str = "") -> str:
    return CHAIN
