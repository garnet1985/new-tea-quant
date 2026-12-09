"""nav/feedback：按 tone 选安抚或感谢。"""

from __future__ import annotations

import re
from typing import ClassVar

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

CHAIN_SOOTHE = "feedback/soothe"
CHAIN_THANKS = "feedback/thanks"

_UPSET_RE = re.compile(
    r"(气死|愤怒|火大|生气|投诉|骗子|坑爹|坑人|垃圾|废物|滚蛋|太差|失望透顶|忍无可忍)",
)


def is_upset(text: str, tone: str = "neutral") -> bool:
    if str(tone or "").strip().lower() in {"frustrated", "impatient"}:
        return True
    return bool(_UPSET_RE.search(str(text or "")))


class FeedbackNavStep(NavStep):
    id: ClassVar[str] = "nav/feedback"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        tone = str(ctx.extras.get("tone") or ctx.short.get("tone") or "neutral")
        upset = is_upset(ctx.user_text, tone)
        next_id = CHAIN_SOOTHE if upset else CHAIN_THANKS
        return StepResult(
            status="continue",
            next=next_id,
            summary=f"nav/feedback → {next_id}",
            short_patch={
                "intent": "feedback",
                "tone": tone,
                "feedback_upset": upset,
            },
        )


def route(text: str = "", *, tone: str = "neutral") -> str:
    return CHAIN_SOOTHE if is_upset(text, tone) else CHAIN_THANKS
