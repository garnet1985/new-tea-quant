"""chat/companion — 陪聊（骨架：可注入 draft；真 LLM 待 loop 接线）。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ChatCompanionChain(ChainStep):
    id: ClassVar[str] = "chat/companion"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "llm"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["web_search", "read_url"]}

    def run(self, ctx: StepContext) -> StepResult:
        draft = str(ctx.extras.get("chat_draft") or "").strip()
        if not draft:
            draft = (
                "哈哈好呀，我在呢。"
                "有想聊的尽管说；要是想搞策略回测或看报告，随时喊新茶。"
            )
        turns = int(ctx.short.get("chat_turns") or 0) + 1
        return StepResult(
            status="done",
            output=draft,
            summary="chat/companion",
            short_patch={
                "intent": "chat",
                "status": "done",
                "path": ["companion"],
                "chat_turns": turns,
                "last_intent": "chat",
            },
        )
