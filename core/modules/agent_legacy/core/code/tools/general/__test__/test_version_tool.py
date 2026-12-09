"""产品 / 模块版本只读。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.tools.general.version_tool import (
    lookup_product_version,
)
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.tools.tool_runner import run_tool


def test_lookup_product_version_reads_system_json():
    out = lookup_product_version({})
    assert out["ok"] is True
    assert out.get("product_version")
    assert out.get("source") == "core/system.json"


def test_lookup_includes_agent_module_version():
    out = lookup_product_version({"module": "agent"})
    assert out["ok"] is True
    assert out.get("module_version")
    assert "agent" in str(out.get("module_source") or "")


def test_runner_wires_lookup_product_version():
    out = run_tool(ToolCatalog(), "lookup_product_version", {"module": "agent"})
    assert out.get("ok") is True
    # 本仓库当前：产品与 agent 模块版本不必相同
    assert out.get("product_version")
    assert out.get("module_version")
