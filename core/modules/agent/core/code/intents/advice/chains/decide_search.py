"""advice/decide_search — 要不要 call search（借用）；否 → 直接回复。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.nav import patterns as P

CHAIN_REPLY = "advice/reply"


def needs_external_search(text: str) -> bool:
    """策略想法本身通常不搜；夹带新闻/宏观/外网事实核验时才 call search。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if P.is_spot_quote_question(raw):
        return True
    if P.is_web_knowledge_question(raw):
        return True
    return False


class AdviceDecideSearchChain(ChainStep):
    id: ClassVar[str] = "advice/decide_search"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or [])
        if "decide_search" not in path:
            path = path + ["decide_search"]
        if needs_external_search(ctx.user_text):
            return StepResult(
                status="call",
                call_intent="search",
                return_to=CHAIN_REPLY,
                summary="advice/decide_search → call search",
                short_patch={
                    "intent": "advice",
                    "path": path,
                    "need_search": True,
                },
            )
        return StepResult(
            status="continue",
            next=CHAIN_REPLY,
            summary="advice/decide_search → reply",
            short_patch={
                "intent": "advice",
                "path": path,
                "need_search": False,
            },
        )
