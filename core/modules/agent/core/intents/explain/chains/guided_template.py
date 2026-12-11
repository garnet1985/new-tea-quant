"""explain/guided_template — 报告支路：引导模版 + gather 材料。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, List, Mapping

from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.intents.explain.chains.reply import search_pass_through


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
            draft = _compose_guided(ctx.short, scenario)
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


def _compose_guided(short: Dict[str, Any], scenario: str) -> str:
    hits = list(short.get("explain_hits") or [])
    lines: List[str] = [
        f"（引导模版：{scenario}）",
        "下面按总览 → 关键结果 → 推论 → 下一步来读这份本机结果；不构成投资建议。",
        "",
    ]
    report_bits = [h for h in hits if h.get("source") in {"report", "wiki", "index"}]
    if report_bits:
        lines.append("材料摘录：")
        for hit in report_bits[:4]:
            text = (hit.get("text") or "").replace("\n", " ")[:240]
            label = hit.get("strategy") or hit.get("path") or hit.get("source")
            lines.append(f"- {label}: {text}")
    else:
        # 本机没摘到报告材料：透传 call search 带回的答复（含其诚实 miss 文案）
        search_text = search_pass_through(short)
        if search_text:
            lines.append(search_text)
        else:
            lines.append("（尚未取到报告正文；您可以点名策略名或报告类型再问一次。）")
    return "\n".join(lines)
