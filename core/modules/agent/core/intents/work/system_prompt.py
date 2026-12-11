"""Worker system prompt loader（文案在 ``intents/work/prompts/``；按 lane/kind 挂 pack）。"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence, Set, Tuple

from core.modules.agent.core.infra.llm.prompt_common import (
    param_text,
    product_identity_text,
)
from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
from core.modules.agent.core.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.infra.userspace.prompts import append_userspace_prompt

# lane.kind → 追加 pack 相对路径（相对 agent/core/）
_PACK_ROOT = "intents/work/prompts/packs"


def _read_doc_clip(path: Path, *, max_chars: int, heading: str) -> str:
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if not text:
        return ""
    if len(text) > max_chars:
        text = text[:max_chars] + "\n…\n"
    return f"{heading}\n\n{text}"


def _card_clip(doc_id: str, *, max_chars: int, heading: str) -> str:
    """从 ntq_knowledge wiki 读 how-to 卡正文（SSOT；模块 docs 不再存短卡）。"""
    from core.modules.agent.core.intents.work.doc_catalog import (
        card_by_id,
        load_card_body,
    )

    card = card_by_id(doc_id)
    if card is None:
        return ""
    text = load_card_body(card, max_chars=max_chars)
    if not text:
        return ""
    return f"{heading}\n\n{text}"


def _packs_for(lane: str, kind: str) -> Tuple[str, ...]:
    lane_key = str(lane or "").strip()
    kind_key = str(kind or "").strip()
    if lane_key == "strategy":
        if kind_key == "ideate":
            return (f"{_PACK_ROOT}/strategy_plan.md",)
        if kind_key == "author":
            return (
                f"{_PACK_ROOT}/strategy_plan.md",
                f"{_PACK_ROOT}/strategy_write.md",
            )
        if kind_key.startswith("run."):
            return (f"{_PACK_ROOT}/strategy_report.md",)
        if kind_key.startswith("analyze."):
            return (
                f"{_PACK_ROOT}/strategy_report.md",
                f"{_PACK_ROOT}/strategy_analyze.md",
            )
        if kind_key == "ops.scan":
            return (
                f"{_PACK_ROOT}/strategy_scan.md",
                f"{_PACK_ROOT}/strategy_report.md",
            )
        if kind_key == "investigate":
            return (
                f"{_PACK_ROOT}/strategy_write.md",
                f"{_PACK_ROOT}/strategy_report.md",
                f"{_PACK_ROOT}/strategy_analyze.md",
                f"{_PACK_ROOT}/strategy_scan.md",
            )
        # 未知 strategy kind：给写作+报告薄包，避免空壳
        return (
            f"{_PACK_ROOT}/strategy_write.md",
            f"{_PACK_ROOT}/strategy_report.md",
        )
    if lane_key == "tag":
        return (f"{_PACK_ROOT}/tag.md",)
    if lane_key == "data_ext":
        return (f"{_PACK_ROOT}/data_ext.md",)
    if lane_key == "data_ops":
        return (f"{_PACK_ROOT}/data_ops.md",)
    return ()


def _read_doc_clip(path: Path, *, max_chars: int, heading: str) -> str:
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if not text:
        return ""
    if len(text) > max_chars:
        text = text[:max_chars] + "\n…\n"
    return f"{heading}\n\n{text}"


def load_worker_packs(lane: str = "", kind: str = "") -> str:
    chunks: list[str] = []
    for rel in _packs_for(lane, kind):
        try:
            text = load_prompt(rel).rstrip()
        except (OSError, FileNotFoundError, ValueError):
            continue
        if text:
            chunks.append(text)
            # 写作 / 排查包：固定注入短目录 + hooks 短卡
            if rel.endswith("strategy_write.md"):
                from core.modules.agent.core.intents.work.doc_catalog import (
                    catalog_index_text,
                )

                index = catalog_index_text()
                if index:
                    chunks.append(
                        "## How-to 短目录（系统注入；换文只许从表内 id 选）\n\n"
                        + index
                    )
                hooks = _card_clip(
                    "hooks",
                    max_chars=8_000,
                    heading="## 策略钩子短卡（系统注入，优先遵守）",
                )
                if hooks:
                    chunks.append(hooks)
                settings = _card_clip(
                    "settings",
                    max_chars=8_000,
                    heading="## 策略 settings 短卡（系统注入，优先遵守）",
                )
                if settings:
                    chunks.append(settings)
    return "\n\n".join(chunks)


def worker_system_prompt(
    catalog: ToolCatalog,
    *,
    allowed_tool_names: Optional[Set[str]] = None,
    work_lane: str = "",
    work_kind: str = "",
) -> str:
    tools_lines = []
    for spec in catalog.list_tools():
        if not spec.implemented:
            continue
        if allowed_tool_names is not None and spec.name not in allowed_tool_names:
            continue
        tools_lines.append(
            f"- {spec.name}：{spec.description} 参数：{param_text(spec.parameters)}"
        )
    tools = "\n".join(tools_lines) if tools_lines else "（无已实现工具）"
    packs = load_worker_packs(work_lane, work_kind)
    body = load_prompt(
        "intents/work/prompts/system.md",
        variables={
            "identity": product_identity_text(include_can_do=False),
            "tools": tools,
            "packs": packs if packs else "（本作业无额外流程包）",
        },
    ).rstrip()
    return append_userspace_prompt(body, "worker")
