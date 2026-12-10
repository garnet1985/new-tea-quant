"""explain/reply — 用 gather 材料拼解释（套 answer_style 语气约束）。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, List, Mapping

from core.modules.agent.core.infra.llm.prompt_loader import load_prompt, load_reply
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class ExplainReplyChain(ChainStep):
    id: ClassVar[str] = "explain/reply"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["reply"]
        draft = str(ctx.extras.get("explain_draft") or "").strip()
        if not draft:
            draft = _compose(ctx.short)
        if not draft:
            try:
                draft = load_reply("explain_stub").strip()
            except Exception:
                draft = (
                    "这块我可以按产品文档帮您讲清楚。"
                    "更细的用法或报告解读，您可以再具体问一句。"
                )
        return StepResult(
            status="done",
            output=draft,
            summary="explain/reply",
            short_patch={"intent": "explain", "status": "done", "path": path},
        )


def _compose(short: Dict[str, Any]) -> str:
    hits = list(short.get("explain_hits") or [])
    if not hits:
        return ""
    style = ""
    try:
        style = load_prompt("intents/explain/prompts/answer_style.md").rstrip()
    except Exception:
        style = ""

    lines: List[str] = []
    # 先结论：取第一条材料的短句
    first = hits[0]
    lead = (first.get("text") or first.get("title") or "").strip().split("\n")[0][
        :120
    ]
    if lead:
        lines.append(lead if lead.endswith("。") else lead + "。")
    lines.append("")
    lines.append("依据本机材料：")
    for hit in hits[:5]:
        src = hit.get("source") or ""
        path = hit.get("path") or hit.get("title") or hit.get("module") or src
        text = (hit.get("text") or "").replace("\n", " ")[:200]
        lines.append(f"- [{src}] {path}: {text}")
    if style:
        # 不把整份 style 塞给用户；只作口吻提示落在文末轻约束
        lines.append("")
        lines.append("（以上按产品文档归纳，不构成投资建议。）")
    return "\n".join(lines).strip()
