"""advice/local_scan — 了解本地现有数据（只读投影）。"""

from __future__ import annotations

from typing import ClassVar, List, Mapping

from core.modules.agent.core.infra.loop.invoke import invoke_allowed
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog

# 只读：有什么策略/表/数据源（不写、不搜外网）
_LOCAL_READONLY = (
    "list_strategy_summaries",
    "list_data_tables",
    "list_data_sources",
    "list_tag_summaries",
)


def _catalog(ctx: StepContext) -> ToolCatalog:
    cat = ctx.extras.get("catalog")
    return cat if isinstance(cat, ToolCatalog) else ToolCatalog()


class AdviceLocalScanChain(ChainStep):
    id: ClassVar[str] = "advice/local_scan"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": list(_LOCAL_READONLY)}

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        snap = ctx.extras.get("local_snapshot")
        if snap is None:
            catalog = _catalog(ctx)
            bits: List[str] = []
            for name in _LOCAL_READONLY:
                out = invoke_allowed(self, catalog, name, {}, short=short)
                res = out.get("result") or {}
                if not out.get("ok"):
                    bits.append(f"{name}: err")
                    continue
                n = int(
                    res.get("count")
                    or len(
                        res.get("summaries")
                        or res.get("items")
                        or res.get("sources")
                        or res.get("keys")
                        or res.get("tables")
                        or []
                    )
                )
                bits.append(f"{name}={n}")
            snap = {"summary": "; ".join(bits)}

        path = list(short.get("path") or [])
        if "local_scan" not in path:
            path = path + ["local_scan"]
        return StepResult(
            status="continue",
            next="advice/decide_search",
            summary="advice/local_scan",
            short_patch={
                "intent": "advice",
                "path": path,
                "local_scan": "done",
                "local_snapshot": snap,
                "visited": short.get("visited"),
            },
        )
