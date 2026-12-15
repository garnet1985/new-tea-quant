"""typed.post_process.* 投影与写路径。"""

from __future__ import annotations

import json
from pathlib import Path

from core.infra.module_manager import (
    CONTENT_KIND_POST_PROCESS_PROCESSORS,
    ModuleManager,
)
from core.infra.module_manager.contracts import ContentRoot, ModuleRecord
from core.infra.module_manager.core import typed_registry
from core.modules.post_process.manager_bridge import KIND, wire_module_manager


def _custom_rec(name: str, root: Path) -> ModuleRecord:
    return ModuleRecord(
        name=name,
        package="custom",
        group="tools",
        version="0.1.0",
        min_compatible_core="0.6.0",
        description="",
        display_title=None,
        root=root,
        enabled=True,
        can_disable=True,
        health="ok",
    )


def test_typed_post_process_catalog_and_toggle(tmp_path, monkeypatch):
    typed_registry.clear_typed_backends()
    mod_root = tmp_path / "modules" / "demo_ext"
    processors = mod_root / "post_process" / "post_processors"
    processors.mkdir(parents=True)
    path = processors / "demo_pipe" / "post_processor.json"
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

    rec = _custom_rec("demo_ext", mod_root)
    monkeypatch.setattr(
        ModuleManager,
        "list_active_code_modules",
        staticmethod(lambda: [rec]),
    )
    monkeypatch.setattr(
        ModuleManager,
        "list_content_roots",
        staticmethod(
            lambda kind, *, require_exists=True: [
                ContentRoot(
                    kind=CONTENT_KIND_POST_PROCESS_PROCESSORS,
                    path=processors.resolve(),
                    module="demo_ext",
                    source="custom_module",
                )
            ]
            if kind == CONTENT_KIND_POST_PROCESS_PROCESSORS
            else []
        ),
    )
    monkeypatch.setattr(
        ModuleManager,
        "list_content_root_paths",
        staticmethod(
            lambda kind: [processors.resolve()]
            if kind == CONTENT_KIND_POST_PROCESS_PROCESSORS
            else []
        ),
    )

    wire_module_manager()
    name = ModuleManager.typed_name(KIND, "demo_pipe")
    assert name == "typed.post_process.demo_pipe"

    rec_typed = ModuleManager.get(name)
    assert rec_typed is not None
    assert rec_typed.package == "custom"
    assert rec_typed.can_disable is True
    assert rec_typed.enabled is True
    assert rec_typed.typed_kind == KIND
    assert rec_typed.typed_key == "demo_pipe"
    assert any(m["name"] == name for m in ModuleManager.catalog())

    updated = ModuleManager.set_enabled(name, False)
    assert updated.enabled is False
    assert ModuleManager.is_enabled(name) is False
    disk = json.loads(path.read_text(encoding="utf-8"))
    assert disk["is_enabled"] is False

    ModuleManager.set_enabled(name, True)
    assert ModuleManager.is_enabled(name) is True
    typed_registry.clear_typed_backends()
