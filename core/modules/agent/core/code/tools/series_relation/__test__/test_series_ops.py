"""series_ops 合并入口。"""

from __future__ import annotations

from unittest.mock import patch

from core.modules.agent.core.code.tools.series_relation.ops import (
    SERIES_OPS_ACTIONS,
    series_ops,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


def test_catalog_and_dispatch():
    assert ToolCatalog().get("series_ops") is not None
    assert ToolCatalog().get("create_series_relation") is None
    with patch(
        "core.modules.agent.core.code.tools.series_relation.ops.run_mod.run_series_relation",
        return_value={"ok": True},
    ) as mock_fn:
        out = series_ops({"action": "run", "key": "demo"})
    assert out["ok"] is True
    assert out["action"] == "run"
    mock_fn.assert_called_once_with({"key": "demo"})
    assert SERIES_OPS_ACTIONS == frozenset(
        {"create", "write", "validate", "run"}
    )
