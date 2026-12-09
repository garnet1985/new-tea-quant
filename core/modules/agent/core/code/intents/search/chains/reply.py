"""search/reply — 呈现找到的答案（骨架；真合成后续接 LLM）。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class SearchReplyChain(ChainStep):
    id: ClassVar[str] = "search/reply"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["reply"]
        draft = str(ctx.extras.get("search_draft") or "").strip()
        if not draft:
            if ctx.short.get("local_enough"):
                draft = "已在本机找到相关信息（详情待工具结果填入）。"
            elif "web_search" in path:
                draft = "已走外网检索路径（详情待 web_search 结果填入）。"
            else:
                draft = "暂未找到可核对的答案。"
        return StepResult(
            status="done",
            output=draft,
            summary="search/reply",
            short_patch={"intent": "search", "status": "done", "path": path},
        )
