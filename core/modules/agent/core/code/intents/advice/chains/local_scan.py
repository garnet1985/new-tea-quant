"""advice/local_scan — 了解本地现有数据（只读投影；工具闸留给 loop 接线）。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

# 只读：有什么策略/表/数据源（不写、不搜外网）
_LOCAL_READONLY = (
    "list_strategy_summaries",
    "list_data_tables",
    "list_data_sources",
    "list_tag_summaries",
)


class AdviceLocalScanChain(ChainStep):
    id: ClassVar[str] = "advice/local_scan"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": list(_LOCAL_READONLY)}

    def run(self, ctx: StepContext) -> StepResult:
        # loop 未接工具执行前：只记一步；有 extras.local_snapshot 则原样带上
        snap = ctx.extras.get("local_snapshot")
        patch = {
            "intent": "advice",
            "path": ["local_scan"],
            "local_scan": "done",
        }
        if snap is not None:
            patch["local_snapshot"] = snap
        return StepResult(
            status="continue",
            next="advice/decide_search",
            summary="advice/local_scan",
            short_patch=patch,
        )
