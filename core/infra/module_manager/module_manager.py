"""ModuleManager 门面 — 模块发现、清单、custom enable。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core import scanner


class ModuleManager:
    """统一模块清单（core/system/custom）；仅 custom 可改 enabled。"""

    @staticmethod
    def list_modules() -> List[ModuleRecord]:
        return scanner.scan_modules()

    @staticmethod
    def get(name: str) -> Optional[ModuleRecord]:
        key = str(name or "").strip()
        if not key:
            return None
        for record in scanner.scan_modules():
            if record.name == key:
                return record
        return None

    @staticmethod
    def find_dir(name: str) -> Optional[Path]:
        return scanner.find_module_dir(name)

    @staticmethod
    def catalog() -> List[Dict[str, Any]]:
        return [
            r.to_catalog_dict()
            for r in scanner.scan_modules()
            if not str(r.name).startswith("_invalid:")
        ]

    @staticmethod
    def is_enabled(name: str) -> bool:
        record = ModuleManager.get(name)
        if record is None:
            return False
        return bool(record.enabled)

    @staticmethod
    def set_enabled(name: str, enabled: bool) -> ModuleRecord:
        key = str(name or "").strip()
        record = ModuleManager.get(key)
        if record is None:
            raise ValueError("module_not_found")
        if not record.can_disable:
            raise ValueError("module_not_custom")
        mapping = scanner.load_enabled_map()
        mapping[key] = bool(enabled)
        scanner.save_enabled_map(mapping)
        updated = ModuleManager.get(key)
        if updated is None:
            raise ValueError("module_not_found")
        return updated


__all__ = ["ModuleManager"]
