"""Guide system prompt loaders（文案在 ``content/specific/explain/``）。"""

from __future__ import annotations

from typing import FrozenSet

from core.modules.agent_legacy.core.code.executor.shared.prompt_common import (
    param_text,
    product_identity_text,
)
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_prompt
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.userspace.prompts import append_userspace_prompt

WIKI_READ_TOOLS: FrozenSet[str] = frozenset(
    {
        "web_search",
        "read_url",
        "search_wiki",
        "lookup_framework_index",
        "lookup_settings_field",
        "lookup_product_version",
        "list_module_docs",
        "search_module_docs",
        "read_module_doc",
        "search_core_code",
        "read_core_code",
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
        "read_execution_report",
        "read_attribution_report",
        "read_scan_report",
        "read_rolling_report",
        "list_indicators",
        "list_stock_pool_dimensions",
        "preview_stock_filter",
        "list_markets",
        "describe_market",
        "list_strategy_entities",
        "read_sim_series",
        "check_data_freshness",
        "list_data_contract_keys",
        "list_custom_modules",
    }
)


def arch_system_prompt() -> str:
    return load_prompt("specific/explain/arch.md").rstrip()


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
        "specific/explain/wiki.md",
        variables={
            "identity": product_identity_text(),
            "tools": tools,
        },
    ).rstrip()
    style = load_prompt("specific/explain/answer_style.md").rstrip()
    if style:
        body += "\n\n" + style
    excerpt = str(docs_excerpt or "").strip()
    if excerpt:
        body += "\n\n说明书摘录：\n" + excerpt
    return append_userspace_prompt(body, "explain")
