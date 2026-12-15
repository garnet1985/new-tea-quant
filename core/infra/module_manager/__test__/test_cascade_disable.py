"""disable 预览与连带关闭。"""

from __future__ import annotations

from pathlib import Path

import yaml

from core.infra.module_manager import ModuleManager


def _write_custom(root: Path, name: str, *, deps_yaml: str = "[]") -> None:
    mod = root / "modules" / name
    mod.mkdir(parents=True)
    (mod / "module_info.yaml").write_text(
        "\n".join(
            [
                f"name: {name}",
                "package: custom",
                "group: tools",
                "version: 1.0.0",
                "min_compatible_core: 0.6.0",
                "description: test",
                f"dependencies: {deps_yaml}",
                "changelog: []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def _patch_userspace(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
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
    return userspace, config_root


def test_preview_and_cascade_chain(tmp_path, monkeypatch):
    userspace, config_root = _patch_userspace(tmp_path, monkeypatch)
    # base ← mid ← top
    _write_custom(userspace, "base")
    _write_custom(
        userspace,
        "mid",
        deps_yaml="\n  - name: base\n    min_version: \"1.0.0\"",
    )
    _write_custom(
        userspace,
        "top",
        deps_yaml="\n  - name: mid\n    min_version: \"1.0.0\"",
    )

    preview = ModuleManager.preview_disable("base")
    assert preview is not None
    assert preview.module == "base"
    assert set(preview.cascade) == {"mid", "top"}
    assert preview.to_dict()["requires_confirm"] is True
    # 逆拓扑：top → mid → base
    assert preview.will_disable == ["top", "mid", "base"]

    ModuleManager.set_enabled("base", False, cascade=True)
    assert ModuleManager.is_enabled("base") is False
    assert ModuleManager.is_enabled("mid") is False
    assert ModuleManager.is_enabled("top") is False

    disk = yaml.safe_load((config_root / "module_enabled.yaml").read_text(encoding="utf-8"))
    assert disk["base"] is False
    assert disk["mid"] is False
    assert disk["top"] is False


def test_disable_without_dependents_no_cascade_flag(tmp_path, monkeypatch):
    userspace, _ = _patch_userspace(tmp_path, monkeypatch)
    _write_custom(userspace, "lonely")
    preview = ModuleManager.preview_disable("lonely")
    assert preview is not None
    assert preview.cascade == []
    assert preview.will_disable == ["lonely"]
    assert preview.to_dict()["requires_confirm"] is False

    updated = ModuleManager.set_enabled("lonely", False)
    assert updated.enabled is False
