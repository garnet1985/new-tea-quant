"""Worker system prompt loader（文案在 ``content/specific/worker/``；按 lane/kind 挂 pack）。"""

from __future__ import annotations

from typing import Optional, Sequence, Set, Tuple

from core.modules.agent_legacy.core.code.executor.shared.prompt_common import (
    param_text,
    product_identity_text,
)
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_prompt
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.userspace.prompts import append_userspace_prompt

# lane.kind → 追加 pack 相对路径（相对 content/）
_PACK_ROOT = "specific/worker/packs"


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


def load_worker_packs(lane: str = "", kind: str = "") -> str:
    chunks: list[str] = []
    for rel in _packs_for(lane, kind):
        try:
            text = load_prompt(rel).rstrip()
        except (OSError, FileNotFoundError, ValueError):
            continue
        if text:
            chunks.append(text)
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
        "specific/worker/system.md",
        variables={
            "identity": product_identity_text(include_can_do=False),
            "tools": tools,
            "packs": packs if packs else "（本作业无额外流程包）",
        },
    ).rstrip()
    return append_userspace_prompt(body, "worker")
