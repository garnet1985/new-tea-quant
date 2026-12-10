"""data_ext_ops 合并入口。"""

from __future__ import annotations

from unittest.mock import patch

from core.modules.agent.core.code.tools.data.ext_ops import (
    DATA_EXT_RESOURCES,
    data_ext_ops,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import _HANDLERS


def test_catalog_registers_data_ext_ops_only():
    cat = ToolCatalog()
    assert cat.get("data_ext_ops") is not None
    assert "data_ext_ops" in _HANDLERS
    for old in (
        "create_table",
        "write_table_files",
        "validate_table",
        "ensure_physical_table",
        "create_data_source",
        "write_data_source_files",
        "register_data_source",
        "validate_data_source",
        "create_data_contract",
        "write_data_contract_files",
        "register_data_contract_key",
        "validate_data_contract",
    ):
        assert cat.get(old) is None
        assert old not in _HANDLERS


def test_missing_resource():
    out = data_ext_ops({"action": "validate", "key": "x"})
    assert out["ok"] is False
    assert "resource" in out["error"]


def test_table_ensure_ok():
    with patch(
        "core.modules.agent.core.code.tools.data.ext_ops.table_ensure.ensure_physical_table",
        return_value={"ok": True, "key": "x"},
    ) as mock_fn:
        out = data_ext_ops(
            {"resource": "table", "action": "ensure", "key": "x"}
        )
    assert out["ok"] is True
    assert out["resource"] == "table"
    assert out["action"] == "ensure"
    mock_fn.assert_called_once_with({"key": "x"})


def test_table_cannot_register():
    out = data_ext_ops({"resource": "table", "action": "register", "key": "x"})
    assert out["ok"] is False
    assert "不支持" in out["error"]


def test_resources():
    assert DATA_EXT_RESOURCES == frozenset(
        {"table", "data_source", "data_contract"}
    )
