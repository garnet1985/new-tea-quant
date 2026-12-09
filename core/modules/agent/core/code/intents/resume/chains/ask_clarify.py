"""resume/ask_clarify：私有 confirm；跨轮最多 N 次。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.policy.conf import RESUME_CLARIFY_MAX


class ResumeAskClarifyChain(ChainStep):
    id: ClassVar[str] = "resume/ask_clarify"
    kind: ClassVar[StepKind] = "chain"
    repeat_max: ClassVar[int] = RESUME_CLARIFY_MAX

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["ask_clarify"]
        count = int(ctx.short.get("resume_clarify_count") or 0)
        # 本轮若带着「已澄清够了」的 extras → handoff
        if ctx.extras.get("resume_enough") is True:
            cand = dict(ctx.short.get("resume_candidate") or {})
            intent = str(cand.get("intent") or ctx.extras.get("clarify_intent") or "work")
            next_id = str(cand.get("next_id") or ctx.extras.get("clarify_next") or "") or None
            return StepResult(
                status="handoff",
                handoff_intent=str(intent).strip() or "work",
                next=next_id,
                summary="resume/ask_clarify → handoff (enough)",
                short_patch={
                    "path": path,
                    "resume_clarifying": False,
                    "resume_clarify_count": count,
                },
            )

        count += 1
        if count > RESUME_CLARIFY_MAX:
            return StepResult(
                status="continue",
                next="resume/apologize",
                summary="resume/ask_clarify → apologize (max)",
                short_patch={
                    "path": path,
                    "resume_clarify_count": count,
                    "resume_clarifying": False,
                },
            )

        try:
            reply = load_reply("confirm", variables={"text": ctx.user_text or "继续"}).strip()
        except Exception:
            reply = "您想继续哪一件事？补一句目标或上次做到哪，我接着做。"

        return StepResult(
            status="done",
            output=reply,
            summary="resume/ask_clarify",
            short_patch={
                "path": path,
                "resume_clarifying": True,
                "resume_clarify_count": count,
                "status": "suspended",
            },
        )
