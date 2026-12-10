"""settings 字段核验：存在性 / 迁出，而不是专用 FAQ。"""

from __future__ import annotations

from core.modules.agent.core.code.tools.general.settings_field_tool import (
    lookup_settings_field,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import run_tool


def test_fees_not_in_active_settings():
    out = lookup_settings_field({"field": "fees"})
    assert out["ok"] is True
    assert out["in_settings"] is False
    assert out["status"] == "ignored"
    assert "market_rules" in out["ssot"]
    assert "module_doc" in out["next"] or "search_files" in out["next"]


def test_goal_still_active():
    out = lookup_settings_field({"field": "goal"})
    assert out["ok"] is True
    assert out["in_settings"] is True
    assert out["status"] == "active"


def test_unknown_field_points_to_search():
    out = lookup_settings_field({"field": "totally_made_up_block"})
    assert out["ok"] is True
    assert out["in_settings"] is False
    assert out["status"] == "unknown"
    assert "module_doc" in out["next"] or "search_knowledge" in out["next"]


def test_runner_wires_lookup_settings_field():
    out = run_tool(ToolCatalog(), "lookup_settings_field", {"field": "fees"})
    assert out.get("ok") is True
    assert out.get("in_settings") is False
