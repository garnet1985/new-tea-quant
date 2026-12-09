"""explain gather：本地材料（wiki / 报告 / 代码只读）。

完整工具环仍待 loop 接线；此处接契约与 short。``miss`` = 不够解释。
"""

from __future__ import annotations

from typing import ClassVar, Mapping, Sequence, Tuple

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

_WIKI_TOOLS: Tuple[str, ...] = (
    "wiki_search",
    "list_module_docs",
    "search_module_docs",
    "read_module_doc",
    "read_file",
    "search_files",
)
_REPORT_TOOLS: Tuple[str, ...] = _WIKI_TOOLS + (
    "read_execution_report",
    "read_attribution_report",
    "read_scan_report",
    "read_rolling_report",
    "list_strategy_summaries",
    "list_tag_summaries",
    "read_tag_report",
)
_CODE_TOOLS: Tuple[str, ...] = (
    "list_module_docs",
    "search_module_docs",
    "read_module_doc",
    "lookup_framework_index",
    "list_dir",
    "search_files",
    "read_file",
)


class _GatherBase(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    decide_next: ClassVar[str]
    tools: ClassVar[Sequence[str]]
    # 未接线工具时默认是否够：concept/code 偏够；report 偏不够
    default_enough: ClassVar[bool] = True

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": list(self.tools)}

    def run(self, ctx: StepContext) -> StepResult:
        forced = ctx.extras.get("wiki_enough")
        hit = ctx.extras.get("wiki_hit")
        if forced is False:
            enough = False
        elif forced is True:
            enough = True
        elif hit is not None:
            enough = bool(hit)
        else:
            enough = self.default_enough

        path = list(ctx.short.get("path") or [])
        path = path + [self.id.split("/", 1)[-1]]
        return StepResult(
            status="continue",
            next=self.decide_next,
            miss=not enough,
            summary=f"{self.id} enough={enough}",
            short_patch={
                "intent": "explain",
                "path": path,
                "wiki_enough": enough,
            },
        )


class ExplainGatherConceptChain(_GatherBase):
    id: ClassVar[str] = "explain/gather_concept"
    decide_next: ClassVar[str] = "explain/decide_concept"
    tools: ClassVar[Sequence[str]] = _WIKI_TOOLS
    default_enough: ClassVar[bool] = True


class ExplainGatherReportChain(_GatherBase):
    id: ClassVar[str] = "explain/gather_report"
    decide_next: ClassVar[str] = "explain/decide_report"
    tools: ClassVar[Sequence[str]] = _REPORT_TOOLS
    default_enough: ClassVar[bool] = False


class ExplainGatherCodeChain(_GatherBase):
    id: ClassVar[str] = "explain/gather_code"
    decide_next: ClassVar[str] = "explain/decide_code"
    tools: ClassVar[Sequence[str]] = _CODE_TOOLS
    default_enough: ClassVar[bool] = True
