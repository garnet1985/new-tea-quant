"""typed.post_process.* 投影与写路径。"""

from __future__ import annotations

import json
from pathlib import Path

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.core import typed_registry
from core.modules.post_process.manager_bridge import KIND, wire_module_manager


def _patch_processors(tmp_path, monkeypatch):
    root = tmp_path / "post_processors"
    root.mkdir(parents=True)
    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_post_processors_directory",
        staticmethod(lambda: root),
    )
    return root


def test_typed_post_process_catalog_and_toggle(tmp_path, monkeypatch):
    typed_registry.clear_typed_backends()
    root = _patch_processors(tmp_path, monkeypatch)
    path = root / "demo_pipe" / "post_processor.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "key": "demo_pipe",
                "name": "演示管道",
                "is_enabled": True,
                "adapters": {},
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    wire_module_manager()
    name = ModuleManager.typed_name(KIND, "demo_pipe")
    assert name == "typed.post_process.demo_pipe"

    rec = ModuleManager.get(name)
    assert rec is not None
    assert rec.package == "custom"
    assert rec.can_disable is True
    assert rec.enabled is True
    assert rec.typed_kind == KIND
    assert rec.typed_key == "demo_pipe"
    assert any(m["name"] == name for m in ModuleManager.catalog())

    updated = ModuleManager.set_enabled(name, False)
    assert updated.enabled is False
    assert ModuleManager.is_enabled(name) is False
    disk = json.loads(path.read_text(encoding="utf-8"))
    assert disk["is_enabled"] is False

    ModuleManager.set_enabled(name, True)
    assert ModuleManager.is_enabled(name) is True
    typed_registry.clear_typed_backends()
