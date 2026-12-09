"""preview_stock_filter 干跑。"""

from __future__ import annotations

from types import SimpleNamespace

from core.modules.agent_legacy.core.code.tools.data import preview_stock_filter as mod
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.tools.tool_runner import run_tool


def test_preview_stock_filter_counts(monkeypatch) -> None:
    class _List:
        def filter_ids(self, **_kwargs):
            return ["600000.SH", "000001.SZ", "600519.SH"]

    monkeypatch.setattr(
        mod,
        "DataManager",
        lambda: SimpleNamespace(stock=SimpleNamespace(list=_List())),
    )
    out = mod.preview_stock_filter(
        {"include": {"market": ["SSE"]}, "sample_limit": 2}
    )
    assert out["ok"] is True
    assert out["count"] == 3
    assert out["sample_ids"] == ["600000.SH", "000001.SZ"]


def test_preview_rejects_bad_dim() -> None:
    out = mod.preview_stock_filter({"include": {"foo": ["x"]}})
    assert out["ok"] is False


def test_runner_wires_preview_stock_filter(monkeypatch) -> None:
    class _List:
        def filter_ids(self, **_kwargs):
            return []

    monkeypatch.setattr(
        mod,
        "DataManager",
        lambda: SimpleNamespace(stock=SimpleNamespace(list=_List())),
    )
    assert ToolCatalog().get("preview_stock_filter") is not None
    out = run_tool(
        ToolCatalog(),
        "preview_stock_filter",
        {"include": {"list_status": ["L"]}},
    )
    assert out.get("ok") is True
    assert out.get("count") == 0
