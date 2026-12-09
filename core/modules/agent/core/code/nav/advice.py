"""nav/advice：无策略/其他分支；入口固定进 local_scan。

流程图：本地数据 → 需要 search? → call web search | 回复；call 接回仍是 advice/reply。
"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

CHAIN_LOCAL = "advice/local_scan"


class AdviceNavStep(NavStep):
    id: ClassVar[str] = "nav/advice"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def run(self, ctx: StepContext) -> StepResult:
        del ctx
        return StepResult(
            status="continue",
            next=CHAIN_LOCAL,
            summary="nav/advice → local_scan",
            short_patch={"intent": "advice"},
        )


def route(_text: str = "") -> str:
    """返回首条 chain id（loop 未接全时供 run 使用）。"""
    return CHAIN_LOCAL
