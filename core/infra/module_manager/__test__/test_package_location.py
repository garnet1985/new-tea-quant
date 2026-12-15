"""位置 × package 双重校验。"""

from pathlib import Path

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.core.scanner import expected_package, scan_modules


def _write_info(root: Path, *, name: str, package: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "module_info.yaml").write_text(
        "\n".join(
            [
                f"name: {name}",
                f"package: {package}",
                f"group: {package if package != 'custom' else 'tools'}",
                "version: 0.1.0",
                "min_compatible_core: 0.6.0",
                "description: test",
                "dependencies: []",
                "changelog: []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def _patch_roots(tmp_path, monkeypatch, *, project: Path, userspace: Path) -> None:
    from core.infra.module_manager.core.scanner import clear_scan_cache

    config_root = userspace / "system" / "config"
    config_root.mkdir(parents=True, exist_ok=True)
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
        lambda: config_root / "module_enabled.yaml",
    )
    clear_scan_cache()


def test_expected_package_by_location(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_project_root",
        staticmethod(lambda: project),
    )
    assert expected_package("custom", tmp_path / "anywhere") == "custom"
    assert expected_package("core", project / "core" / "modules" / "x") == "core"
    assert expected_package("core", project / "core" / "infra" / "y") == "core"
    assert expected_package("core", project / "core" / "bff") == "core"


def test_core_path_declaring_custom_is_error(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    core_mod = project / "core" / "modules" / "fake_ext"
    _write_info(core_mod, name="fake_ext", package="custom")
    # Minimal core tree so rglob finds only our fixture (no real core scan)
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    rec = ModuleManager.get("fake_ext")
    assert rec is not None
    assert rec.health == "error"
    assert "package_location_mismatch" in (rec.health_detail or "")
    assert rec.can_disable is False
    assert rec.enabled is False


def test_userspace_declaring_core_is_error(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    (project / "core").mkdir(parents=True)
    userspace = tmp_path / "userspace"
    custom_mod = userspace / "modules" / "bad_core"
    _write_info(custom_mod, name="bad_core", package="core")
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    rec = ModuleManager.get("bad_core")
    assert rec is not None
    assert rec.health == "error"
    assert "package_location_mismatch" in (rec.health_detail or "")
    assert rec.can_disable is False


def test_userspace_custom_ok(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    (project / "core").mkdir(parents=True)
    userspace = tmp_path / "userspace"
    custom_mod = userspace / "modules" / "ok_ext"
    _write_info(custom_mod, name="ok_ext", package="custom")
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    rec = ModuleManager.get("ok_ext")
    assert rec is not None
    assert rec.health == "ok"
    assert rec.package == "custom"
    assert rec.can_disable is True
    assert rec.enabled is True


def test_core_modules_path_expects_core(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    core_mod = project / "core" / "modules" / "biz"
    _write_info(core_mod, name="modules.biz", package="core")
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    assert expected_package("core", core_mod) == "core"
    rec = next(r for r in scan_modules() if r.name == "modules.biz")
    assert rec.health == "ok"
    assert rec.package == "core"
    assert rec.can_disable is False


def test_core_infra_path_expects_core(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    infra_mod = project / "core" / "infra" / "thing"
    _write_info(infra_mod, name="infra.thing", package="core")
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    assert expected_package("core", infra_mod) == "core"
    rec = next(r for r in scan_modules() if r.name == "infra.thing")
    assert rec.health == "ok"
    assert rec.package == "core"
    assert rec.can_disable is False


def test_legacy_system_package_is_mismatch(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    infra_mod = project / "core" / "infra" / "legacy"
    _write_info(infra_mod, name="infra.legacy", package="system")
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    rec = next(r for r in scan_modules() if r.name == "infra.legacy")
    assert rec.health == "error"
    assert "package_location_mismatch" in (rec.health_detail or "")


def test_custom_name_collision_keeps_first(tmp_path, monkeypatch, caplog):
    import logging

    project = tmp_path / "proj"
    (project / "core").mkdir(parents=True)
    userspace = tmp_path / "userspace"
    first = userspace / "modules" / "a_first"
    second = userspace / "modules" / "z_second"
    _write_info(first, name="dup_ext", package="custom")
    _write_info(second, name="dup_ext", package="custom")
    _patch_roots(tmp_path, monkeypatch, project=project, userspace=userspace)

    with caplog.at_level(logging.WARNING, logger="core.infra.module_manager.core.scanner"):
        rows = scan_modules(enabled_map={})

    ok = ModuleManager.get("dup_ext")
    assert ok is not None
    assert ok.health == "ok"
    assert ok.root == first.resolve() or ok.root == first

    invalids = [
        r
        for r in rows
        if r.name == "dup_ext"
        and r.health == "error"
        and "name_collision_with_custom" in (r.health_detail or "")
    ]
    assert invalids
    assert any(second.name in str(r.root) or "z_second" in str(r.root) for r in invalids)
    assert any("module name collision" in rec.message for rec in caplog.records)

    catalog = ModuleManager.catalog()
    assert sum(1 for m in catalog if m["name"] == "dup_ext") == 2
    assert any(
        m["name"] == "dup_ext" and m["health"] == "error" for m in catalog
    )
