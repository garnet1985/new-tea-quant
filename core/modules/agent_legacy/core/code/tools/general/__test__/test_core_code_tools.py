"""核心代码只读：白名单模块 search / 片段 read。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.tools.general.core_code_tools import (
    read_core_code,
    search_core_code,
)
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.tools.tool_runner import run_tool


def test_search_market_rules_mount():
    out = search_core_code({"query": "mount", "module": "market_rules"})
    assert out["ok"] is True
    assert out["count"] >= 1
    assert any(h["module"] == "market_rules" for h in out["hits"])


def test_read_market_rules_init_snippet():
    out = read_core_code(
        {"module": "market_rules", "path": "__init__.py", "start_line": 1, "end_line": 40}
    )
    assert out["ok"] is True
    assert "MarketRules" in out["content"]
    assert out["path"] == "__init__.py"


def test_rejects_path_escape():
    out = read_core_code({"module": "market_rules", "path": "../agent/__init__.py"})
    assert out["ok"] is False


def test_runner_wires_core_code():
    out = run_tool(
        ToolCatalog(),
        "search_core_code",
        {"query": "fee_components", "module": "market_rules"},
    )
    assert out.get("ok") is True
