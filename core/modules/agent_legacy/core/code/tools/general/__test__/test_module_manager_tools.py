"""list/set custom modules。"""

from __future__ import annotations

from types import SimpleNamespace

from core.modules.agent_legacy.core.code.tools.general import module_manager_tools as mod
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.tools.tool_runner import run_tool


def test_list_custom_modules_filters(monkeypatch) -> None:
    rows = [
        SimpleNamespace(
            name="ntq_demo",
            package="custom",
            typed_kind=None,
            display_title="Demo",
            version="0.1.0",
            enabled=True,
            health="ok",
            can_disable=True,
            description="demo",
        ),
        SimpleNamespace(
            name="modules.agent_legacy",
            package="core",
            typed_kind=None,
            display_title="Agent",
            version="0.6.2",
            enabled=True,
            health="ok",
            can_disable=False,
            description="core",
        ),
        SimpleNamespace(
            name="typed.post_process.x",
            package="custom",
            typed_kind="post_process",
            display_title="x",
            version="0.1.0",
            enabled=True,
            health="ok",
            can_disable=True,
            description="typed",
        ),
    ]
    monkeypatch.setattr(
        mod.ModuleManager, "list_modules", staticmethod(lambda: rows)
    )
    out = mod.list_custom_modules({})
    assert out["ok"] is True
    assert out["count"] == 1
    assert out["modules"][0]["name"] == "ntq_demo"


def test_set_module_enabled_cascade_gate(monkeypatch) -> None:
    preview = SimpleNamespace(
        cascade=["dep_a"],
        to_dict=lambda: {
            "module": "ntq_demo",
            "will_disable": ["dep_a", "ntq_demo"],
            "cascade": ["dep_a"],
            "requires_confirm": True,
        },
    )
    monkeypatch.setattr(
        mod.ModuleManager, "preview_disable", staticmethod(lambda _n: preview)
    )
    called: list[tuple] = []

    def _set(*a, **k):
        called.append((a, k))
        raise AssertionError("should not set without cascade")

    monkeypatch.setattr(mod.ModuleManager, "set_enabled", staticmethod(_set))
    out = mod.set_module_enabled(
        {"name": "ntq_demo", "is_enabled": False, "cascade": False}
    )
    assert out["ok"] is False
    assert out["outcome"] == "cascade_required"
    assert called == []


def test_runner_wires_list_custom_modules(monkeypatch) -> None:
    monkeypatch.setattr(
        mod.ModuleManager, "list_modules", staticmethod(lambda: [])
    )
    assert ToolCatalog().get("list_custom_modules") is not None
    out = run_tool(ToolCatalog(), "list_custom_modules", {})
    assert out.get("ok") is True
