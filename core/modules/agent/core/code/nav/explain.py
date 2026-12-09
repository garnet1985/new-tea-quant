"""nav/explain：external | concept | report | code。

- external → call search（兜底，接回 reply）
- concept / report / code → 对应 gather chain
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
from core.modules.agent.core.code.intents.explain.classify import (
    BRANCH_CODE,
    BRANCH_CONCEPT,
    BRANCH_EXTERNAL,
    BRANCH_REPORT,
    classify_branch,
)

CHAIN_GATHER_CONCEPT = "explain/gather_concept"
CHAIN_GATHER_REPORT = "explain/gather_report"
CHAIN_GATHER_CODE = "explain/gather_code"
CHAIN_REPLY = "explain/reply"

_BRANCH_CHAIN = {
    BRANCH_CONCEPT: CHAIN_GATHER_CONCEPT,
    BRANCH_REPORT: CHAIN_GATHER_REPORT,
    BRANCH_CODE: CHAIN_GATHER_CODE,
}


class ExplainNavStep(NavStep):
    id: ClassVar[str] = "nav/explain"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        branch = classify_branch(ctx.user_text)
        if branch == BRANCH_EXTERNAL:
            return StepResult(
                status="call",
                call_intent="search",
                return_to=CHAIN_REPLY,
                summary="nav/explain → call search (external)",
                short_patch={
                    "intent": "explain",
                    "explain_branch": branch,
                    "need_search": True,
                },
            )
        next_id = _BRANCH_CHAIN[branch]
        return StepResult(
            status="continue",
            next=next_id,
            summary=f"nav/explain → {next_id}",
            short_patch={"intent": "explain", "explain_branch": branch},
        )


def route(text: str) -> str:
    """返回首步：call:search | gather chain id。"""
    branch = classify_branch(text)
    if branch == BRANCH_EXTERNAL:
        return "call:search"
    return _BRANCH_CHAIN[branch]
