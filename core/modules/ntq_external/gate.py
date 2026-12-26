"""官网层是否启用（ModuleManager；不依赖本包业务实现）。"""

from __future__ import annotations

MODULE_NAME = "modules.ntq_external"


def is_enabled() -> bool:
    """是否启用官网层。

    清单有记录时跟 ``ModuleManager``；Manager/扫描异常时 **fail-open**
    （安装早期仍可登记 trace / 调官网），避免误关。
    """
    try:
        from core.infra.module_manager import ModuleManager

        record = ModuleManager.get(MODULE_NAME)
        if record is None:
            return False
        return bool(record.enabled)
    except Exception:
        return True


__all__ = ["MODULE_NAME", "is_enabled"]
