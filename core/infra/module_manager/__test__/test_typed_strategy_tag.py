"""typed.strategy.* / typed.tag.* 经 ArtifactOps 写 settings.py。"""

from __future__ import annotations

from pathlib import Path

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core import typed_registry
from core.infra.module_manager.core.typed_registry import typed_module_name
from core.modules.strategy.core.services.artifact_ops.settings_enabled import (
    set_is_enabled_in_settings_py,
)
from core.modules.strategy.manager_bridge import KIND as STRATEGY_KIND
from core.modules.tag.manager_bridge import KIND as TAG_KIND


def _settings_body(*, key: str, enabled: bool) -> str:
    return "\n".join(
        [
            "settings = {",
            f'    "is_enabled": {"True" if enabled else "False"},',
            '    "meta": {',
            f'        "key": "{key}",',
            f'        "name": "{key}",',
            "    },",
            '    "simulation": {"execution": {"mode": "entity_based"}},',
            "}",
            "",
        ]
    )


def test_settings_py_is_enabled_roundtrip(tmp_path):
    path = tmp_path / "settings.py"
    path.write_text(_settings_body(key="x", enabled=True), encoding="utf-8")
    set_is_enabled_in_settings_py(path, False)
    assert '"is_enabled": False' in path.read_text(encoding="utf-8")
    set_is_enabled_in_settings_py(path, True)
    assert '"is_enabled": True' in path.read_text(encoding="utf-8")


def test_typed_strategy_backend_via_stub(tmp_path, monkeypatch):
    typed_registry.clear_typed_backends()
    folder = tmp_path / "demo_s"
    folder.mkdir()
    settings = folder / "settings.py"
    settings.write_text(_settings_body(key="demo_s", enabled=True), encoding="utf-8")

    state = {"enabled": True}

    class StubBackend:
        kind = STRATEGY_KIND

        def list_records(self):
            return [
                ModuleRecord(
                    name=typed_module_name(STRATEGY_KIND, "demo_s"),
                    package="custom",
                    group="strategy",
                    version="",
                    min_core_version="",
                    description="demo_s",
                    display_title="demo_s",
                    root=folder,
                    enabled=state["enabled"],
                    can_disable=True,
                    typed_kind=STRATEGY_KIND,
                    typed_key="demo_s",
                )
            ]

        def is_enabled(self, key: str) -> bool:
            return bool(state["enabled"]) if key == "demo_s" else False

        def set_enabled(self, key: str, enabled: bool) -> ModuleRecord:
            set_is_enabled_in_settings_py(settings, bool(enabled))
            state["enabled"] = bool(enabled)
            return self.list_records()[0]

    ModuleManager.register_typed_backend(StubBackend())
    name = ModuleManager.typed_name(STRATEGY_KIND, "demo_s")
    assert ModuleManager.is_enabled(name) is True
    ModuleManager.set_enabled(name, False)
    assert ModuleManager.is_enabled(name) is False
    assert '"is_enabled": False' in settings.read_text(encoding="utf-8")
    typed_registry.clear_typed_backends()


def test_typed_tag_name_shape():
    assert ModuleManager.typed_name(TAG_KIND, "cap") == "typed.tag.cap"
