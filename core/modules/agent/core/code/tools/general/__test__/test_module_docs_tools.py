"""module_doc / core 经 read_file / search_files / list_dir 的 root 分支。"""

from __future__ import annotations

from core.modules.agent.core.code.tools.general.fs_tools import (
    list_dir,
    read_file,
    search_files,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import run_tool


def test_list_market_rules_docs():
    out = list_dir({"root": "module_doc", "module": "market_rules"})
    assert out["ok"] is True
    paths = {d["path"] for d in out["docs"]}
    assert "API.md" in paths
    assert "docs/USER_GUIDE.md" in paths


def test_read_user_guide_has_fee_ssot():
    out = read_file(
        {
            "root": "module_doc",
            "module": "market_rules",
            "path": "USER_GUIDE.md",
        }
    )
    assert out["ok"] is True
    assert "fee_components" in out["content"]
    assert out["path"] == "docs/USER_GUIDE.md"


def test_search_fee_components_hits_market_rules():
    out = search_files(
        {
            "root": "module_doc",
            "query": "fee_components",
            "module": "market_rules",
        }
    )
    assert out["ok"] is True
    assert out["count"] >= 1
    assert any(h["module"] == "market_rules" for h in out["hits"])


def test_old_tools_gone():
    cat = ToolCatalog()
    assert cat.get("module_docs") is None
    assert cat.get("core_code") is None
    out = run_tool(
        cat,
        "list_dir",
        {"root": "module_doc", "module": "market_rules"},
    )
    assert out.get("ok") is True
