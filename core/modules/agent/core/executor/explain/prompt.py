"""Guide system prompt loaders（文案在 ``content/intents/explain/prompts/``）。"""

from __future__ import annotations

from typing import FrozenSet

from core.modules.agent.core.executor.shared.prompt_common import (
    param_text,
    product_identity_text,
)
from core.modules.agent.core.executor.shared.prompt_loader import load_prompt
from core.modules.agent.core.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.infra.userspace.prompts import append_userspace_prompt

# explain 系统提示只挂解读常用只读工具；写作/建表/选股池探查留在 work lane。
WIKI_READ_TOOLS: FrozenSet[str] = frozenset(
    {
        "web_search",
        "read_url",
        "search_knowledge",
        "lookup_settings_field",
        "lookup_product_version",
        "list_dir",
        "search_files",
        "read_file",
        "calculator",
        "preview_data_rows",
        "trading_calendar",
        "get_spot_quote",
        "run_python_snippet",
        "read_progress",
        "list_strategy_summaries",
        "read_report",
        "list_markets",
        "describe_market",
    }
)


def arch_system_prompt() -> str:
    return load_prompt("intents/explain/prompts/arch.md").rstrip()


def wiki_system_prompt(catalog: ToolCatalog, *, docs_excerpt: str = "") -> str:
    tools_lines = []
    for spec in catalog.list_tools():
        if spec.name not in WIKI_READ_TOOLS or not spec.implemented:
            continue
        tools_lines.append(
            f"- {spec.name}：{spec.description} 参数：{param_text(spec.parameters)}"
        )
    tools = "\n".join(tools_lines) if tools_lines else "（无只读工具）"
    body = load_prompt(
        "intents/explain/prompts/wiki.md",
        variables={
            "identity": product_identity_text(),
            "tools": tools,
        },
    ).rstrip()
    style = load_prompt("intents/explain/prompts/answer_style.md").rstrip()
    if style:
        body += "\n\n" + style
    excerpt = str(docs_excerpt or "").strip()
    if excerpt:
        body += "\n\n说明书摘录：\n" + excerpt
    return append_userspace_prompt(body, "explain")
