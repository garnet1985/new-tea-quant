"""官网层是 core 模块，不可关。"""

from __future__ import annotations

from core.infra.module_manager import ModuleManager
from core.modules.ntq_external.gate import MODULE_NAME, is_enabled


def test_catalog_marks_ntq_core_not_toggleable():
    rec = ModuleManager.get(MODULE_NAME)
    assert rec is not None
    assert rec.package == "core"
    assert rec.can_disable is False
    assert rec.enabled is True
    assert is_enabled() is True
