"""Agent post_process tools：薄封装。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.infra.module_manager.contracts import ModuleRecord
from core.modules.agent_legacy.core.code.tools.post_process.create_adapter import (
    create_post_process_adapter,
)


def _rec(name: str, root: Path) -> ModuleRecord:
    return ModuleRecord(
        name=name,
        package="custom",
        group="tools",
        version="0.1.0",
        min_core_version="0.6.0",
        description="",
        display_title=None,
        root=root,
        enabled=True,
        can_disable=True,
        health="ok",
    )


@pytest.fixture()
def adapters_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    adapters = mod_root / "post_process" / "adapters"
    tmpl = tmp_path / "system" / "templates" / "post_process" / "empty_adapter"
    tmpl.mkdir(parents=True)
    (tmpl / "adapter.py").write_text(
        "from core.modules.post_process.contracts import BaseAdapter, ScanSessionReport\n"
        "from typing import Any, Dict\n"
        "class EmptyAdapter(BaseAdapter):\n"
        "    def run(self, session, config, deps): pass\n",
        encoding="utf-8",
    )
    (tmpl / "settings.py").write_text(
        'settings = {"display_name": "空"}\n', encoding="utf-8"
    )
    rec = _rec("demo_ext", mod_root)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_adapter_scaffold_template",
        lambda: tmpl,
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.get",
        staticmethod(lambda name: rec if name == "demo_ext" else None),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.list_active",
        staticmethod(lambda: [rec]),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.list_active_code_modules",
        staticmethod(lambda: [rec]),
    )
    return {"adapters": adapters}


def test_agent_create_adapter(adapters_env: dict[str, Path]) -> None:
    created = create_post_process_adapter({"name": "agent_ad", "module": "demo_ext"})
    assert created.get("ok") is True, created
    assert (adapters_env["adapters"] / "agent_ad" / "adapter.py").is_file()


def test_set_post_processor_enabled_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.modules.agent_legacy.core.code.tools.post_process import enable as enable_mod

    called: dict = {}

    def fake_set(key: str, enabled: bool):
        called["key"] = key
        called["enabled"] = enabled
        return {"key": key, "is_enabled": enabled}

    monkeypatch.setattr(enable_mod.PostProcess, "set_enabled", staticmethod(fake_set))
    out = enable_mod.set_post_processor_enabled(
        {"key": "presenter", "is_enabled": False}
    )
    assert out.get("ok") is True, out
    assert called == {"key": "presenter", "enabled": False}


def test_post_process_run_enabled_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.modules.agent_legacy.core.code.tools.post_process import enable as enable_mod
    from core.modules.post_process.core import run_prefs as prefs_mod

    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_user_prefs_root",
        lambda: prefs,
    )
    off = enable_mod.set_post_process_run_enabled({"enabled": False})
    assert off.get("ok") is True, off
    assert prefs_mod.RunPrefs.is_enabled() is False
    got = enable_mod.get_post_process_run_enabled({})
    assert got.get("ok") is True and got.get("enabled") is False
    on = enable_mod.set_post_process_run_enabled({"enabled": True})
    assert on.get("ok") is True, on
    assert enable_mod.get_post_process_run_enabled({}).get("enabled") is True
