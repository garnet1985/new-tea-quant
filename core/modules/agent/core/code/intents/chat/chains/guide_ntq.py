"""chat/guide_ntq — 首次寒暄：闲聊一句并导回 NTQ。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ChatGuideNtqChain(ChainStep):
    id: ClassVar[str] = "chat/guide_ntq"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        draft = str(ctx.extras.get("chat_draft") or "").strip()
        if not draft:
            draft = (
                "你好呀，我是新茶。"
                "闲聊可以陪着，不过我更拿手的是把想法收成可验证的准则、做历史验证和市场扫描。"
                "想试的话，直接说一个想法或丢一份报告给我就行。"
            )
        turns = int(ctx.short.get("chat_turns") or 0) + 1
        return StepResult(
            status="done",
            output=draft,
            summary="chat/guide_ntq",
            short_patch={
                "intent": "chat",
                "status": "done",
                "path": ["guide_ntq"],
                "chat_turns": turns,
                "last_intent": "chat",
            },
        )
