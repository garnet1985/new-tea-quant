"""feedback 回复 + 异步记官网（用户无感）。"""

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


def _record(text: str) -> bool:
    """软依赖 ntq_external；失败则 kept。"""
    try:
        from userspace.modules.ntq_external.feedback import Feedback
    except ImportError:
        return False
    try:
        return bool(Feedback.submit(rating="note", text=text, source="agent"))
    except Exception:
        return False


class _FeedbackReplyBase(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    upset: ClassVar[bool]

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        body = str(ctx.user_text or "").strip()
        # extras.feedback_recorded 可测强制
        if "feedback_recorded" in ctx.extras:
            recorded = bool(ctx.extras.get("feedback_recorded"))
        else:
            recorded = _record(body)
        if self.upset:
            key = "feedback_upset" if recorded else "feedback_upset_kept"
        else:
            key = "feedback" if recorded else "feedback_kept"
        reply = load_reply(key).strip()
        return StepResult(
            status="done",
            output=reply,
            summary=self.id,
            short_patch={
                "intent": "feedback",
                "status": "done",
                "path": [self.id.split("/", 1)[-1]],
                "feedback_recorded": recorded,
                "feedback_upset": self.upset,
            },
        )


class FeedbackSootheChain(_FeedbackReplyBase):
    id: ClassVar[str] = "feedback/soothe"
    upset: ClassVar[bool] = True


class FeedbackThanksChain(_FeedbackReplyBase):
    id: ClassVar[str] = "feedback/thanks"
    upset: ClassVar[bool] = False
