"""explain/guided_template — 报告支路：引导模版后再回复。

真 present 在 infra/present；此处标记 scenario 并给出可测 output。
"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ExplainGuidedTemplateChain(ChainStep):
    id: ClassVar[str] = "explain/guided_template"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["guided_template"]
        scenario = str(
            ctx.extras.get("present_scenario")
            or ctx.short.get("present_scenario")
            or "backtest_price"
        )
        draft = str(ctx.extras.get("explain_draft") or "").strip()
        if not draft:
            draft = (
                f"（引导模版：{scenario}）"
                "下面按总览 → 关键结果 → 推论 → 下一步来读这份本机结果；"
                "不构成投资建议。"
            )
        return StepResult(
            status="done",
            output=draft,
            summary="explain/guided_template",
            short_patch={
                "intent": "explain",
                "status": "done",
                "path": path,
                "present_scenario": scenario,
                "use_guided_template": True,
            },
        )
