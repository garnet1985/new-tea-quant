"""介绍者 wiki 路径注入 docs_wiki.allowlist。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.explain.docs import load_allowlisted_docs
from core.modules.agent.core.code.executor.explain.prompt import wiki_system_prompt
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


def test_wiki_allowlist_loads_overview():
    docs = load_allowlisted_docs("docs_wiki.allowlist")
    assert "ntq_overview" in docs or "New Tea Quant" in docs or "NTQ" in docs


def test_wiki_system_prompt_embeds_docs_excerpt():
    catalog = ToolCatalog()
    prompt = wiki_system_prompt(catalog, docs_excerpt="### fixture\nhello-wiki-doc")
    assert "说明书摘录" in prompt
    assert "hello-wiki-doc" in prompt
    assert "list_strategy_summaries" in prompt
    assert "search_knowledge" in prompt
    assert "get_spot_quote" in prompt
    assert "找答案" in prompt
    assert "收益成绩单" not in prompt  # 骨架在 present / templates，不在 work system


def test_wiki_read_tools_include_spot_quote():
    from core.modules.agent.core.code.executor.explain.prompt import WIKI_READ_TOOLS

    assert "get_spot_quote" in WIKI_READ_TOOLS


def test_wiki_read_tools_include_fs_roots():
    from core.modules.agent.core.code.executor.explain.prompt import WIKI_READ_TOOLS

    assert "read_file" in WIKI_READ_TOOLS
    assert "search_files" in WIKI_READ_TOOLS
    assert "list_dir" in WIKI_READ_TOOLS
    assert "lookup_settings_field" in WIKI_READ_TOOLS
    assert "search_knowledge" in WIKI_READ_TOOLS
    assert "module_docs" not in WIKI_READ_TOOLS
    assert "core_code" not in WIKI_READ_TOOLS
    catalog = ToolCatalog()
    prompt = wiki_system_prompt(catalog, docs_excerpt="")
    assert "root=module_doc" in prompt or "module_doc" in prompt
    assert "lookup_settings_field" in prompt
    assert "module_docs" not in prompt
    assert "core_code" not in prompt


def test_wiki_read_tools_exclude_work_probes():
    from core.modules.agent.core.code.executor.explain.prompt import WIKI_READ_TOOLS

    for name in (
        "list_indicators",
        "list_stock_pool_dimensions",
        "preview_stock_filter",
        "list_strategy_entities",
        "check_data_freshness",
        "list_data_contract_keys",
        "list_custom_modules",
    ):
        assert name not in WIKI_READ_TOOLS
    assert len(WIKI_READ_TOOLS) <= 20
    catalog = ToolCatalog()
    prompt = wiki_system_prompt(catalog, docs_excerpt="")
    assert "list_indicators" not in prompt
    assert "preview_stock_filter" not in prompt
    assert "list_custom_modules" not in prompt
