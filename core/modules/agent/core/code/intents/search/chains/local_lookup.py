"""search/local_lookup — 本机只读探查；不够则去 web_search。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

_LOCAL_TOOLS = (
    "list_strategy_summaries",
    "list_data_tables",
    "list_data_sources",
    "list_data_contract_keys",
    "search_knowledge",
    "read_file",
    "list_dir",
    "search_files",
    "read_file",
)

CHAIN_DECIDE = "search/decide_enough"


class LocalLookupChain(ChainStep):
    id: ClassVar[str] = "search/local_lookup"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": list(_LOCAL_TOOLS)}

    def run(self, ctx: StepContext) -> StepResult:
        forced = ctx.extras.get("local_enough")
        hit = ctx.extras.get("local_hit")
        if forced is False:
            enough = False
        elif forced is True:
            enough = True
        elif hit is not None:
            enough = bool(hit)
        else:
            # 工具未接：无 hit 视为不够，走 web（与 CONCEPTS 示例一致）
            enough = False

        path = list(ctx.short.get("path") or []) + ["local_lookup"]
        return StepResult(
            status="continue",
            next=CHAIN_DECIDE,
            miss=not enough,
            summary=f"search/local_lookup enough={enough}",
            short_patch={
                "intent": "search",
                "path": path,
                "local_enough": enough,
            },
        )


TOOL_POLICY = LocalLookupChain().tool_policy()
