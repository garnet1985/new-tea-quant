"""介绍者 wiki 路径注入 docs_wiki.allowlist。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.explain.docs import load_allowlisted_docs
from core.modules.agent_legacy.core.code.executor.explain.prompt import wiki_system_prompt
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog


def test_wiki_allowlist_loads_overview():
    docs = load_allowlisted_docs("docs_wiki.allowlist")
    assert "ntq_overview" in docs or "New Tea Quant" in docs or "NTQ" in docs


def test_wiki_system_prompt_embeds_docs_excerpt():
    catalog = ToolCatalog()
    prompt = wiki_system_prompt(catalog, docs_excerpt="### fixture\nhello-wiki-doc")
    assert "说明书摘录" in prompt
    assert "hello-wiki-doc" in prompt
    assert "list_strategy_summaries" in prompt
    assert "lookup_framework_index" in prompt
    assert "get_spot_quote" in prompt
    assert "找答案" in prompt
    assert "收益成绩单" not in prompt  # 骨架在 present / templates，不在 work system


def test_wiki_read_tools_include_spot_quote():
    from core.modules.agent_legacy.core.code.executor.explain.prompt import WIKI_READ_TOOLS

    assert "get_spot_quote" in WIKI_READ_TOOLS


def test_wiki_read_tools_include_module_docs():
    from core.modules.agent_legacy.core.code.executor.explain.prompt import WIKI_READ_TOOLS

    assert "list_module_docs" in WIKI_READ_TOOLS
    assert "search_module_docs" in WIKI_READ_TOOLS
    assert "read_module_doc" in WIKI_READ_TOOLS
    assert "lookup_settings_field" in WIKI_READ_TOOLS
    assert "search_core_code" in WIKI_READ_TOOLS
    assert "read_core_code" in WIKI_READ_TOOLS
    catalog = ToolCatalog()
    prompt = wiki_system_prompt(catalog, docs_excerpt="")
    assert "read_module_doc" in prompt
    assert "lookup_settings_field" in prompt
    assert "search_core_code" in prompt
