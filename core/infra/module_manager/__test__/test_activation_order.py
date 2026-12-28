"""装配序（正向拓扑）。"""

from __future__ import annotations

from pathlib import Path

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


def test_activation_order_deps_before_dependents(tmp_path, monkeypatch):
    userspace = tmp_path / "userspace"
    config_root = userspace / "system" / "config"
    config_root.mkdir(parents=True)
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

    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_userspace_root",
        staticmethod(lambda: userspace),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: config_root / "module_enabled.yaml",
    )

    order = ModuleManager.activation_order()
    assert order.index("base") < order.index("mid") < order.index("top")

    active_names = [r.name for r in ModuleManager.list_active()]
    assert active_names.index("base") < active_names.index("mid")
    assert ModuleManager.is_available("base") is True

    ModuleManager.set_enabled("top", False)
    # mid 无下游启用中 → 可直接关；再关 base 需 cascade
    ModuleManager.set_enabled("mid", False)
    ModuleManager.set_enabled("base", False)
    assert "base" not in ModuleManager.activation_order()
    assert ModuleManager.is_available("base") is False


def test_activation_order_includes_system_leaves():
    order = ModuleManager.activation_order()
    assert "infra.project_context" in order
    assert "infra.module_manager" in order
    # module_manager 依赖 project_context
    assert order.index("infra.project_context") < order.index("infra.module_manager")
