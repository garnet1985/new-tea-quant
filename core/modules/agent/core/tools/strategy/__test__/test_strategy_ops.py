"""strategy_ops 合并入口。"""

from __future__ import annotations

from unittest.mock import patch

from core.modules.agent.core.tools.strategy.ops import (
    STRATEGY_OPS_ACTIONS,
    strategy_ops,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.tools.tool_runner import _HANDLERS


def test_catalog_registers_strategy_ops_only():
    cat = ToolCatalog()
    assert cat.get("strategy_ops") is not None
    assert "strategy_ops" in _HANDLERS
    for old in (
        "create_strategy",
        "write_strategy_files",
        "validate_strategy",
        "set_strategy_enabled",
        "patch_strategy_settings",
        "write_strategy_rolling",
        "validate_strategy_rolling",
    ):
        assert cat.get(old) is None
        assert old not in _HANDLERS


def test_missing_action():
    out = strategy_ops({"key": "demo"})
    assert out["ok"] is False
    assert "action" in out["error"]


def test_unknown_action():
    out = strategy_ops({"action": "nope", "key": "demo"})
    assert out["ok"] is False
    assert "未知 action" in out["error"]


def test_rejects_bad_passthrough():
    out = strategy_ops(
        {"action": "validate", "key": "demo", "rolling_py": "x"}
    )
    assert out["ok"] is False
    assert "不支持的参数" in out["error"]


def test_dispatches_validate():
    with patch(
        "core.modules.agent.core.tools.strategy.ops.validate_mod.validate_strategy",
        return_value={"ok": True, "key": "demo"},
    ) as mock_fn:
        out = strategy_ops({"action": "validate", "key": "demo"})
    assert out["ok"] is True
    assert out["action"] == "validate"
    mock_fn.assert_called_once_with({"key": "demo"})


def test_dispatches_enable_alias():
    with patch(
        "core.modules.agent.core.tools.strategy.ops.enable_mod.set_strategy_enabled",
        return_value={"ok": True, "key": "demo", "is_enabled": True},
    ) as mock_fn:
        out = strategy_ops(
            {"action": "set_enabled", "key": "demo", "is_enabled": True}
        )
    assert out["ok"] is True
    assert out["action"] == "enable"
    mock_fn.assert_called_once_with({"key": "demo", "is_enabled": True})


def test_actions_set():
    assert STRATEGY_OPS_ACTIONS == frozenset(
        {
            "create",
            "write",
            "validate",
            "enable",
            "patch",
            "write_rolling",
            "validate_rolling",
        }
    )


def test_create_existing_is_idempotent_already_done():
    with patch(
        "core.modules.agent.core.tools.strategy.create_strategy.Strategy.scaffold_from_template",
        return_value={"ok": False, "error": "目标已存在: strategies/draft/x"},
    ):
        out = strategy_ops({"action": "create", "key": "draft/x"})
    assert out["ok"] is True
    assert out.get("already_done") is True
    assert "write" in str(out.get("note") or "")
