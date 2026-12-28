"""nav/search：in_app → local；out_of_app → web_search。"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.infra.loop.step import NavStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.intents.search.classify import (
    BRANCH_OUT,
    classify_branch,
    classify_branch_regex,
)

CHAIN_LOCAL = "search/local_lookup"
CHAIN_WEB = "search/web_search"


class SearchNavStep(NavStep):
    id: ClassVar[str] = "nav/search"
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
        if branch == BRANCH_OUT:
            return StepResult(
                status="continue",
                next=CHAIN_WEB,
                summary=f"nav/search → web_search ({branch}/{source})",
                short_patch={
                    "intent": "search",
                    "search_branch": branch,
                    "search_branch_source": source,
                },
            )
        return StepResult(
            status="continue",
            next=CHAIN_LOCAL,
            summary=f"nav/search → local_lookup ({branch}/{source})",
            short_patch={
                "intent": "search",
                "search_branch": branch,
                "search_branch_source": source,
            },
        )


def route(short_or_text=None, *, text: str = "") -> str:
    """返回首条 chain id。``route(text)`` 或 ``route(short, text=…)``。

    无 provider 的探针走正则（UT）；产品路径经 SearchNavStep 用模型。
    """
    if isinstance(short_or_text, str) and not text:
        text = short_or_text
    branch = classify_branch_regex(str(text or ""))
    return CHAIN_WEB if branch == BRANCH_OUT else CHAIN_LOCAL
