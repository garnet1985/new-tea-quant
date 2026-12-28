"""依赖读模型与 enable 闸门。"""

from __future__ import annotations

from pathlib import Path

import yaml

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.core.deps import parse_dependencies, semver_ge


def test_parse_dependencies_mixed():
    specs = parse_dependencies(
        [
            "infra.discovery",
            {"name": "demo_b", "min_version": "1.2.0"},
            {"name": ""},
            "infra.discovery",
        ]
    )
    assert [s.name for s in specs] == ["infra.discovery", "demo_b"]
    assert specs[0].min_version is None
    assert specs[1].min_version == "1.2.0"


def test_semver_ge():
    assert semver_ge("1.2.0", "1.2.0")
    assert semver_ge("1.2.1", "1.2.0")
    assert not semver_ge("1.1.9", "1.2.0")
    assert not semver_ge("bad", "1.0.0")


def test_catalog_exposes_dependencies():
    mm = next(m for m in ModuleManager.catalog() if m["name"] == "infra.module_manager")
    names = {d["name"] for d in mm["dependencies"]}
    assert "infra.project_context" in names
    assert "infra.discovery" in names


def test_dependencies_and_dependents():
    deps = ModuleManager.dependencies_of("infra.module_manager")
    assert {d.name for d in deps} >= {"infra.project_context", "infra.discovery"}
    # project_context 被本模块依赖 → 至少有一个下游
    downs = ModuleManager.dependents_of("infra.project_context")
    assert "infra.module_manager" in downs


def _write_custom(root: Path, name: str, *, version: str = "1.0.0", deps_yaml: str = "[]") -> None:
    mod = root / "modules" / name
    mod.mkdir(parents=True)
    (mod / "module_info.yaml").write_text(
        "\n".join(
            [
                f"name: {name}",
                "package: custom",
                "group: tools",
                f"version: {version}",
                "min_compatible_core: 0.6.0",
                "description: test",
                f"dependencies: {deps_yaml}",
                "changelog: []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def test_enable_refuses_missing_and_disabled_dep(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
    config_root = userspace / "system" / "config"
    config_root.mkdir(parents=True)

    _write_custom(userspace, "ext_a", version="1.0.0", deps_yaml="[]")
    _write_custom(
        userspace,
        "ext_b",
        version="1.0.0",
        deps_yaml="\n  - name: ext_a\n    min_version: \"1.0.0\"",
    )
    _write_custom(
        userspace,
        "ext_c",
        version="1.0.0",
        deps_yaml="\n  - name: missing_mod\n    min_version: \"0.1.0\"",
    )

    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_userspace_root",
        staticmethod(lambda: userspace),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: config_root / "module_enabled.yaml",
    )

    # ext_b 仍启用并依赖 ext_a → 关 a 须 cascade
    try:
        ModuleManager.set_enabled("ext_a", False)
        raise AssertionError("expected cascade_required")
    except ValueError as exc:
        assert str(exc).startswith("cascade_required:")
        assert "ext_b" in str(exc)

    ModuleManager.set_enabled("ext_a", False, cascade=True)
    assert ModuleManager.is_enabled("ext_a") is False
    assert ModuleManager.is_enabled("ext_b") is False

    try:
        ModuleManager.set_enabled("ext_b", True)
        raise AssertionError("expected dependencies_unmet")
    except ValueError as exc:
        assert str(exc).startswith("dependencies_unmet:")
        assert "ext_a:disabled" in str(exc)

    unmet = ModuleManager.unmet_dependencies("ext_c")
    assert any(u.name == "missing_mod" and u.reason == "missing" for u in unmet)

    ModuleManager.set_enabled("ext_a", True)
    again = ModuleManager.set_enabled("ext_b", True)
    assert again.enabled is True


def test_enable_refuses_custom_min_version(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
    config_root = userspace / "system" / "config"
    config_root.mkdir(parents=True)

    _write_custom(userspace, "lib_x", version="1.0.0", deps_yaml="[]")
    _write_custom(
        userspace,
        "app_y",
        version="1.0.0",
        deps_yaml="\n  - name: lib_x\n    min_version: \"2.0.0\"",
    )

    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_userspace_root",
        staticmethod(lambda: userspace),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: config_root / "module_enabled.yaml",
    )

    # 先关掉再开，强制走 enable 闸门
    ModuleManager.set_enabled("app_y", False)
    try:
        ModuleManager.set_enabled("app_y", True)
        raise AssertionError("expected version_too_low")
    except ValueError as exc:
        assert "lib_x:version_too_low" in str(exc)

    disk = yaml.safe_load((config_root / "module_enabled.yaml").read_text(encoding="utf-8"))
    assert disk["app_y"] is False
