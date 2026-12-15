"""scan_modules 短 TTL 缓存。"""

from pathlib import Path

from core.infra.module_manager.core import scanner


def _write_info(root: Path, *, name: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "module_info.yaml").write_text(
        "\n".join(
            [
                f"name: {name}",
                "package: custom",
                "group: tools",
                "version: 0.1.0",
                "min_compatible_core: 0.6.1",
                "description: test",
                "dependencies: []",
                "changelog: []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def test_scan_cache_hits_within_ttl(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    (project / "core").mkdir(parents=True)
    userspace = tmp_path / "userspace"
    mod = userspace / "modules" / "cached"
    _write_info(mod, name="cached_ext")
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
    scanner.clear_scan_cache()

    calls = {"n": 0}
    real_uncached = scanner._scan_modules_uncached

    def wrapped(mapping):
        calls["n"] += 1
        return real_uncached(mapping)

    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner._scan_modules_uncached",
        wrapped,
    )

    first = scanner.scan_modules()
    second = scanner.scan_modules()
    assert calls["n"] == 1
    assert any(r.name == "cached_ext" for r in first)
    assert any(r.name == "cached_ext" for r in second)

    scanner.clear_scan_cache()
    third = scanner.scan_modules()
    assert calls["n"] == 2
    assert any(r.name == "cached_ext" for r in third)


def test_explicit_enabled_map_bypasses_cache(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    (project / "core").mkdir(parents=True)
    userspace = tmp_path / "userspace"
    mod = userspace / "modules" / "x"
    _write_info(mod, name="x_ext")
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
    scanner.clear_scan_cache()

    calls = {"n": 0}
    real_uncached = scanner._scan_modules_uncached

    def wrapped(mapping):
        calls["n"] += 1
        return real_uncached(mapping)

    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner._scan_modules_uncached",
        wrapped,
    )

    scanner.scan_modules(enabled_map={})
    scanner.scan_modules(enabled_map={})
    assert calls["n"] == 2
