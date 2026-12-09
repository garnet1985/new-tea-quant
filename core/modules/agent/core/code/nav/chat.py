"""nav/chat：连续闲聊 | 首次→明确意图? 陪聊 : 导回 NTQ。"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.nav import patterns as P

CHAIN_COMPANION = "chat/companion"
CHAIN_GUIDE = "chat/guide_ntq"


def is_continuing_chat(short: dict) -> bool:
    if int(short.get("chat_turns") or 0) >= 1:
        return True
    return str(short.get("last_intent") or "") == "chat"


def has_clear_chat_topic(text: str) -> bool:
    """非纯打招呼 → 有话题，可陪聊。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if P.is_greeting(raw):
        return False
    # 极短寒暄
    if len(raw) <= 2 and raw in {"嗯", "哦", "哈", "嗨"}:
        return False
    return True


class ChatNavStep(NavStep):
    id: ClassVar[str] = "nav/chat"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        if is_continuing_chat(ctx.short):
            return StepResult(
                status="continue",
                next=CHAIN_COMPANION,
                summary="nav/chat → companion (ongoing)",
                short_patch={"intent": "chat", "chat_mode": "ongoing"},
            )
        if has_clear_chat_topic(ctx.user_text):
            return StepResult(
                status="continue",
                next=CHAIN_COMPANION,
                summary="nav/chat → companion (clear topic)",
                short_patch={"intent": "chat", "chat_mode": "first_topic"},
            )
        return StepResult(
            status="continue",
            next=CHAIN_GUIDE,
            summary="nav/chat → guide_ntq",
            short_patch={"intent": "chat", "chat_mode": "first_greet"},
        )


def route(short: dict | None = None, *, text: str = "") -> str:
    short = short or {}
    if is_continuing_chat(short):
        return CHAIN_COMPANION
    if has_clear_chat_topic(text):
        return CHAIN_COMPANION
    return CHAIN_GUIDE
