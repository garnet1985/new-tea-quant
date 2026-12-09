"""模块契约文档只读工具（market_rules 试点）。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.tools.general.module_docs_tools import (
    list_module_docs,
    read_module_doc,
    search_module_docs,
)
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.tools.tool_runner import run_tool


def test_list_market_rules_docs():
    out = list_module_docs({"module": "market_rules"})
    assert out["ok"] is True
    paths = {d["path"] for d in out["docs"]}
    assert "API.md" in paths
    assert "docs/USER_GUIDE.md" in paths


def test_read_user_guide_has_fee_ssot():
    out = read_module_doc({"module": "market_rules", "path": "USER_GUIDE.md"})
    assert out["ok"] is True
    assert "fee_components" in out["content"]
    assert out["path"] == "docs/USER_GUIDE.md"


def test_search_fee_components_hits_market_rules():
    out = search_module_docs({"query": "fee_components", "module": "market_rules"})
    assert out["ok"] is True
    assert out["count"] >= 1
    assert any(h["module"] == "market_rules" for h in out["hits"])


def test_runner_wires_module_docs():
    out = run_tool(ToolCatalog(), "list_module_docs", {"module": "market_rules"})
    assert out.get("ok") is True
