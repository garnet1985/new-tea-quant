"""explain/reply — 用 gather 材料拼解释（套 answer_style 语气约束）。

零材料时不装懂：优先透传 call search 带回的答复；再落诚实 miss 文案
（``explain_exhausted``）。禁止自信 stub。
"""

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
        # decide 合成的草稿（short）优先；无草稿走模板拼贴降级
        draft = str(ctx.short.get("explain_draft") or "").strip()
        if not draft:
            draft = _compose(ctx.short)
        if not draft:
            # 本机没摘到材料时：先透传 call search 带回的答复（含其诚实 miss 文案）
            draft = search_pass_through(ctx.short)
        if not draft:
            try:
                draft = load_reply("explain_exhausted").strip()
            except Exception:
                draft = "这题我暂时没查到足够依据，怕跟您说错。您可以换个问法再试。"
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


def search_pass_through(short: Dict[str, Any]) -> str:
    """call search 带回的答复直接透传（search 侧已含诚实 miss 文案）。"""
    materials = short.get("search_materials")
    if isinstance(materials, str):
        return materials.strip()
    return ""
