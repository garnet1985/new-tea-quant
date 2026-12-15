"""custom 装配：import + activate()。"""

from pathlib import Path

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.core.activation import (
    custom_import_name,
    reset_activation_state_for_tests,
)


def _write_custom(
    userspace: Path,
    folder: str,
    *,
    name: str,
    with_activate: bool = True,
    boom: bool = False,
) -> Path:
    root = userspace / "modules" / folder
    root.mkdir(parents=True, exist_ok=True)
    (root / "module_info.yaml").write_text(
        "\n".join(
            [
                f"name: {name}",
                "package: custom",
                "group: tools",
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
    if boom:
        body = (
            "def activate():\n"
            "    raise RuntimeError('activate_boom')\n"
        )
    elif with_activate:
        body = (
            "FLAG = {'n': 0}\n"
            "\n"
            "def activate():\n"
            "    FLAG['n'] += 1\n"
        )
    else:
        body = "FLAG = {'n': 0}\n"
    (root / "__init__.py").write_text(body, encoding="utf-8")
    return root


def _patch(tmp_path, monkeypatch, userspace: Path, project: Path):
    import sys

    (project / "core").mkdir(parents=True, exist_ok=True)
    (userspace / "__init__.py").write_text('"""test userspace"""\n', encoding="utf-8")
    (userspace / "modules").mkdir(parents=True, exist_ok=True)
    (userspace / "modules" / "__init__.py").write_text(
        '"""test modules"""\n', encoding="utf-8"
    )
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
    from core.infra.project_context.core.path_manager import PathManager

    for key in list(sys.modules):
        if key == "userspace" or key.startswith("userspace."):
            del sys.modules[key]
    PathManager.clear_userspace_cache()
    PathManager.bind_userspace_package(userspace)
    reset_activation_state_for_tests()


def test_custom_import_name(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    root = _write_custom(userspace, "demo_ext", name="demo_ext")
    _patch(tmp_path, monkeypatch, userspace, project)
    assert custom_import_name(root) == "userspace.modules.demo_ext"


def test_activate_custom_calls_activate(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    _write_custom(userspace, "demo_ext", name="demo_ext")
    _patch(tmp_path, monkeypatch, userspace, project)

    results = ModuleManager.activate_custom()
    assert any(r.name == "demo_ext" and r.ok for r in results)

    import userspace.modules.demo_ext as demo

    assert demo.FLAG["n"] == 1

    # 本进程不重复装配
    again = ModuleManager.activate_custom()
    assert any(r.detail == "already_activated" for r in again if r.name == "demo_ext")
    assert demo.FLAG["n"] == 1


def test_activate_failure_does_not_raise(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    userspace = tmp_path / "userspace"
    _write_custom(userspace, "bad_ext", name="bad_ext", boom=True)
    _patch(tmp_path, monkeypatch, userspace, project)

    results = ModuleManager.activate_custom()
    bad = next(r for r in results if r.name == "bad_ext")
    assert bad.ok is False
    assert "activate_boom" in (bad.detail or "")
