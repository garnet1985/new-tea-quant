"""官网层 gate 与 package:custom。"""

from __future__ import annotations

from core.infra.module_manager import ModuleManager
from core.modules.ntq_external.gate import MODULE_NAME, is_enabled


def test_catalog_marks_ntq_custom_toggleable():
    rec = ModuleManager.get(MODULE_NAME)
    assert rec is not None
    assert rec.package == "custom"
    assert rec.can_disable is True
    assert rec.group == "official"
    assert rec.enabled is True
    assert is_enabled() is True


def test_disable_ntq_flips_gate(tmp_path, monkeypatch):
    config_root = tmp_path / "config"
    config_root.mkdir(parents=True)
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: config_root / "module_enabled.yaml",
    )

    assert ModuleManager.is_enabled(MODULE_NAME) is True
    ModuleManager.set_enabled(MODULE_NAME, False)
    assert ModuleManager.is_enabled(MODULE_NAME) is False
    assert is_enabled() is False

    ModuleManager.set_enabled(MODULE_NAME, True)
    assert is_enabled() is True
