"""tag_ops 合并入口。"""

from __future__ import annotations

from unittest.mock import patch

from core.modules.agent.core.code.tools.tag.ops import TAG_OPS_ACTIONS, tag_ops
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import _HANDLERS


def test_catalog_registers_tag_ops_only():
    cat = ToolCatalog()
    assert cat.get("tag_ops") is not None
    assert "tag_ops" in _HANDLERS
    for old in (
        "create_tag",
        "write_tag_files",
        "validate_tag",
        "set_tag_enabled",
        "start_tag",
    ):
        assert cat.get(old) is None
        assert old not in _HANDLERS


def test_missing_action():
    out = tag_ops({"key": "demo"})
    assert out["ok"] is False
    assert "action" in out["error"]


def test_dispatches_start():
    with patch(
        "core.modules.agent.core.code.tools.tag.ops.start_mod.start_tag",
        return_value={"ok": True, "task_id": "tag-1"},
    ) as mock_fn:
        out = tag_ops({"action": "run", "key": "demo"})
    assert out["ok"] is True
    assert out["action"] == "start"
    mock_fn.assert_called_once_with({"key": "demo"})


def test_actions_set():
    assert TAG_OPS_ACTIONS == frozenset(
        {"create", "write", "validate", "enable", "start"}
    )
