"""声明式 settings_slots.yaml 发现。"""

from __future__ import annotations

from pathlib import Path

import yaml

from core.bff.APIs.platform.modules.contributors import (
    collect_content_items,
    collect_nav_items,
)
from core.bff.APIs.platform.modules.slot_manifest import SETTINGS_SLOTS_REL


def _write_custom_with_slots(userspace: Path, *, name: str = "demo_slots") -> Path:
    root = userspace / "modules" / name
    root.mkdir(parents=True, exist_ok=True)
    (userspace / "__init__.py").write_text('"""us"""\n', encoding="utf-8")
    (userspace / "modules" / "__init__.py").write_text('"""m"""\n', encoding="utf-8")
    (root / "module_info.yaml").write_text(
        "\n".join(
            [
                f"name: {name}",
                "package: custom",
                "group: tools",
                "version: 0.1.0",
                "min_compatible_core: 0.6.0",
                "description: slot demo",
                "dependencies: []",
                "changelog: []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (root / "ui").mkdir(parents=True, exist_ok=True)
    manifest = {
        "settings_nav": [
            {
                "id": f"nav.{name}",
                "order": 900,
                "ui": {
                    "type": "nav_item",
                    "label": f"{name}.nav",
                    "section": "demo_slots_section",
                },
                "meta": {},
            },
            {
                "id": f"nav.{name}.collide",
                "order": 901,
                "ui": {
                    "type": "nav_item",
                    "label": "collide",
                    "section": "ai",
                },
                "meta": {},
            },
        ],
        "settings_content": {
            "demo_slots_section": [
                {
                    "id": f"{name}.intro",
                    "order": 10,
                    "ui": {
                        "type": "message",
                        "body": f"{name}.body",
                        "status": "info",
                    },
                    "meta": {},
                }
            ]
        },
    }
    (root / SETTINGS_SLOTS_REL).write_text(
        yaml.safe_dump(manifest, allow_unicode=True),
        encoding="utf-8",
    )
    (root / "__init__.py").write_text("\n", encoding="utf-8")
    return root


def _patch_userspace(tmp_path, monkeypatch, userspace: Path) -> None:
    project = tmp_path / "proj"
    (project / "core").mkdir(parents=True)
    config = userspace / "system" / "config"
    config.mkdir(parents=True)
    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_project_root",
        staticmethod(lambda: project),
    )
    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_userspace_root",
        staticmethod(lambda: userspace),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: config / "module_enabled.yaml",
    )


def test_manifest_nav_and_content_discovered(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
    _write_custom_with_slots(userspace)
    _patch_userspace(tmp_path, monkeypatch, userspace)

    nav = collect_nav_items()
    ids = [n["id"] for n in nav]
    assert "nav.demo_slots" in ids
    assert "nav.demo_slots.collide" not in ids  # 官方 section=ai 被拒
    hit = next(n for n in nav if n["id"] == "nav.demo_slots")
    assert hit["module"] == "demo_slots"
    assert hit["ui"]["section"] == "demo_slots_section"

    content = collect_content_items("demo_slots_section")
    assert len(content) == 1
    assert content[0]["id"] == "demo_slots.intro"
    assert content[0]["module"] == "demo_slots"


def test_disabled_custom_not_in_slots(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
    _write_custom_with_slots(userspace)
    _patch_userspace(tmp_path, monkeypatch, userspace)

    from core.infra.module_manager import ModuleManager

    ModuleManager.set_enabled("demo_slots", False)
    assert collect_nav_items() == []
    assert collect_content_items("demo_slots_section") == []
