from pathlib import Path

import yaml

from core.infra.module_manager import ModuleManager


def test_custom_module_enable_roundtrip(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
    modules = userspace / "modules" / "demo_ext"
    modules.mkdir(parents=True)
    (modules / "module_info.yaml").write_text(
        "\n".join(
            [
                "name: demo_ext",
                "package: custom",
                "group: tools",
                "version: 0.1.0",
                "min_core_version: 0.6.0",
                "description: test",
                "dependencies: []",
                "changelog: []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    config_root = userspace / "system" / "config"
    config_root.mkdir(parents=True)

    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_userspace_root",
        staticmethod(lambda: userspace),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: config_root / "module_enabled.yaml",
    )

    rec = ModuleManager.get("demo_ext")
    assert rec is not None
    assert rec.package == "custom"
    assert rec.can_disable is True
    assert rec.enabled is True

    updated = ModuleManager.set_enabled("demo_ext", False)
    assert updated.enabled is False
    disk = yaml.safe_load((config_root / "module_enabled.yaml").read_text(encoding="utf-8"))
    assert disk["demo_ext"] is False

    again = ModuleManager.set_enabled("demo_ext", True)
    assert again.enabled is True
