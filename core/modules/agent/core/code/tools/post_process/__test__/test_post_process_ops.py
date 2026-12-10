"""post_process_ops 合并入口。"""

from __future__ import annotations

from unittest.mock import patch

from core.modules.agent.core.code.tools.post_process.ops import (
    POST_PROCESS_RESOURCES,
    post_process_ops,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


def test_catalog_and_get_run():
    assert ToolCatalog().get("post_process_ops") is not None
    assert ToolCatalog().get("run_post_process") is None
    with patch(
        "core.modules.agent.core.code.tools.post_process.ops.en.get_post_process_run_enabled",
        return_value={"ok": True, "enabled": True},
    ) as mock_fn:
        out = post_process_ops({"resource": "control", "action": "get_run"})
    assert out["ok"] is True
    assert out["resource"] == "control"
    assert out["action"] == "get_run"
    mock_fn.assert_called_once_with({})
    assert POST_PROCESS_RESOURCES == frozenset(
        {"adapter", "processor", "control"}
    )
