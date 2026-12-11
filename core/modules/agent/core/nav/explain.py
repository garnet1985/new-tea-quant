"""nav/explain：external | concept | report | code。

- external → call search（兜底，接回 reply）
- concept / report / code → 对应 gather chain
"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.infra.loop.step import NavStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.intents.explain.classify import (
    BRANCH_CODE,
    BRANCH_CONCEPT,
    BRANCH_EXTERNAL,
    BRANCH_REPORT,
    classify_branch,
    classify_branch_regex,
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
        return "llm"

    def run(self, ctx: StepContext) -> StepResult:
        pid = str(ctx.provider_id or "").strip()
        branch = classify_branch(
            ctx.user_text,
            provider_id=pid,
            billing=ctx.billing if isinstance(ctx.billing, dict) else None,
            session_id=ctx.session_id,
        )
        source = "model" if pid else "regex"
        if branch == BRANCH_EXTERNAL:
            return StepResult(
                status="call",
                call_intent="search",
                return_to=CHAIN_REPLY,
                summary=f"nav/explain → call search (external/{source})",
                short_patch={
                    "intent": "explain",
                    "explain_branch": branch,
                    "explain_branch_source": source,
                    "need_search": True,
                },
            )
        next_id = _BRANCH_CHAIN.get(branch) or CHAIN_GATHER_CONCEPT
        return StepResult(
            status="continue",
            next=next_id,
            summary=f"nav/explain → {next_id} ({branch}/{source})",
            short_patch={
                "intent": "explain",
                "explain_branch": branch,
                "explain_branch_source": source,
            },
        )


def route(short_or_text=None, *, text: str = "") -> str:
    """探针：无 provider 时用正则。返回 ``call:search`` 或 gather chain id。"""
    if isinstance(short_or_text, str) and not text:
        text = short_or_text
    branch = classify_branch_regex(str(text or ""))
    if branch == BRANCH_EXTERNAL:
        return "call:search"
    return _BRANCH_CHAIN.get(branch) or CHAIN_GATHER_CONCEPT
