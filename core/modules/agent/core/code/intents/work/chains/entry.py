"""work 入口 chain 骨架：记录支路；真工具环仍在 DEPRECATED executor/worker。

扫描缺数 → continue 到 data_renew 并带 return_to（work 内借用，非 root call）。
后处理编排 → suspend 等确认。
"""

from __future__ import annotations

from typing import ClassVar, Mapping, Optional

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


def _path(ctx: StepContext, tag: str) -> list:
    return list(ctx.short.get("path") or []) + [tag]


class _WorkEntry(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    stub_line: ClassVar[str] = "（work 骨架）已进入该支路；执行链待接线。"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        return StepResult(
            status="done",
            output=self.stub_line,
            summary=self.id,
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, self.id.split("/", 1)[-1]),
                "work_entry": self.id,
            },
        )


class WorkScanChain(_WorkEntry):
    """依赖齐全? → 否借 data_renew；是则交付骨架。"""

    id: ClassVar[str] = "work/scan"
    stub_line: ClassVar[str] = "（work/scan）扫描入口；就绪检查与 start_strategy_job job=scan 待接线。"

    def run(self, ctx: StepContext) -> StepResult:
        ready = ctx.extras.get("deps_ready")
        if ready is False or (
            ready is None and ctx.extras.get("force_data_borrow")
        ):
            return StepResult(
                status="continue",
                next="work/data_renew",
                summary="work/scan → borrow data_renew",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "scan"),
                    "work_entry": self.id,
                    "return_to": "work/scan_exec",
                    "borrow": "data_renew",
                },
            )
        return StepResult(
            status="continue",
            next="work/scan_exec",
            summary="work/scan → scan_exec",
            short_patch={
                "intent": "work",
                "path": _path(ctx, "scan"),
                "work_entry": self.id,
            },
        )


class WorkScanExecChain(_WorkEntry):
    id: ClassVar[str] = "work/scan_exec"
    stub_line: ClassVar[str] = "（work/scan）执行/present 交付骨架（深读归 explain/report）。"


class WorkStrategyAuthorChain(_WorkEntry):
    id: ClassVar[str] = "work/strategy_author"
    stub_line: ClassVar[str] = "（work/strategy·制定）计划→确认→执行 待接线。"

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("await_confirm"):
            return StepResult(
                status="suspend",
                summary="work/strategy_author → blocked_confirm",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="请确认策略计划后再执行。",
            )
        return super().run(ctx)


class WorkStrategyImproveChain(_WorkEntry):
    id: ClassVar[str] = "work/strategy_improve"
    stub_line: ClassVar[str] = "（work/strategy·改进）归因/滚动/新计划 待接线。"


class WorkTagCreateChain(_WorkEntry):
    id: ClassVar[str] = "work/tag_create"
    stub_line: ClassVar[str] = "（work/tag·新）计划→确认→执行 待接线。"

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("await_confirm"):
            return StepResult(
                status="suspend",
                summary="work/tag_create → blocked_confirm",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "tag_create"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="请确认标签计划后再执行。",
            )
        return super().run(ctx)


class WorkTagUpdateChain(_WorkEntry):
    id: ClassVar[str] = "work/tag_update"
    stub_line: ClassVar[str] = "（work/tag·更新）需要更新?→执行 待接线。"

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("need_update") is False:
            return StepResult(
                status="done",
                output="标签已是最新，无需更新。",
                summary="work/tag_update → already_fresh",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "tag_update"),
                    "work_entry": self.id,
                    "already_fresh": True,
                },
            )
        return super().run(ctx)


class WorkDataRenewChain(_WorkEntry):
    id: ClassVar[str] = "work/data_renew"
    stub_line: ClassVar[str] = "（work/data·更新）续期执行骨架。"

    def run(self, ctx: StepContext) -> StepResult:
        return_to = str(ctx.short.get("return_to") or "").strip()
        if return_to:
            return StepResult(
                status="continue",
                next=return_to,
                summary=f"work/data_renew → return {return_to}",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "data_renew"),
                    "work_entry": self.id,
                    "return_to": None,
                    "borrow_done": "data_renew",
                },
            )
        if ctx.extras.get("need_update") is False:
            return StepResult(
                status="done",
                output="数据已经是最新。",
                summary="work/data_renew → already_fresh",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "data_renew"),
                    "already_fresh": True,
                },
            )
        if ctx.extras.get("perms_ok") is False:
            return StepResult(
                status="done",
                output="更新需要会员权限或自定义数据源配置。",
                summary="work/data_renew → no_perms",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "data_renew"),
                    "no_perms": True,
                },
            )
        return super().run(ctx)


class WorkDataLookupChain(_WorkEntry):
    id: ClassVar[str] = "work/data_lookup"
    stub_line: ClassVar[str] = "（work/data·查找）本地汇报骨架。"

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("local_hit") is False:
            return StepResult(
                status="handoff",
                handoff_intent="search",
                summary="work/data_lookup → handoff search",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "data_lookup"),
                    "misroute_from": "work",
                    "work_entry": self.id,
                },
            )
        return super().run(ctx)


class WorkDataContractChain(_WorkEntry):
    id: ClassVar[str] = "work/data_contract"
    stub_line: ClassVar[str] = "（work/data·契约）问询→执行→汇报 待接线。"

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("need_slots"):
            return StepResult(
                status="suspend",
                summary="work/data_contract → ask_clarify",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "data_contract"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="请补充契约键 / 存储等信息。",
            )
        return super().run(ctx)


class WorkAnalyzeChain(_WorkEntry):
    id: ClassVar[str] = "work/analyze"
    stub_line: ClassVar[str] = "（work/analyze）数据关联：问询→执行→汇报 待接线。"


class WorkPostAdapterChain(_WorkEntry):
    id: ClassVar[str] = "work/post_adapter"
    stub_line: ClassVar[str] = "（work/后处理·adapter）写代码|调试 待接线。"


class WorkPostOrchestrateChain(_WorkEntry):
    id: ClassVar[str] = "work/post_orchestrate"
    stub_line: ClassVar[str] = "（work/后处理·编排）计划→确认→执行。"

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("await_confirm", True) and not ctx.extras.get(
            "confirmed"
        ):
            return StepResult(
                status="suspend",
                summary="work/post_orchestrate → blocked_confirm",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "post_orchestrate"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="请确认后处理编排计划后再执行。",
            )
        return super().run(ctx)


class WorkGeneralChain(_WorkEntry):
    id: ClassVar[str] = "work/general"
    stub_line: ClassVar[str] = "（work/通用）启停/导入导出 执行骨架。"


def _entries() -> dict[str, ChainStep]:
    items: list[ChainStep] = [
        WorkScanChain(),
        WorkScanExecChain(),
        WorkStrategyAuthorChain(),
        WorkStrategyImproveChain(),
        WorkTagCreateChain(),
        WorkTagUpdateChain(),
        WorkDataRenewChain(),
        WorkDataLookupChain(),
        WorkDataContractChain(),
        WorkAnalyzeChain(),
        WorkPostAdapterChain(),
        WorkPostOrchestrateChain(),
        WorkGeneralChain(),
    ]
    return {str(c.id): c for c in items}


ENTRY_BY_ID: dict[str, ChainStep] = _entries()


def get_entry(chain_id: str) -> Optional[ChainStep]:
    return ENTRY_BY_ID.get(chain_id)
