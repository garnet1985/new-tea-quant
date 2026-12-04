"""ModuleManager 门面 — 模块发现、清单、依赖、custom enable/disable（含连带）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.infra.module_manager.contracts import (
    DependencySpec,
    DisablePreview,
    ModuleRecord,
    UnmetDependency,
)
from core.infra.module_manager.core import deps as deps_mod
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
    def dependencies_of(name: str) -> List[DependencySpec]:
        return deps_mod.dependencies_of(name, scanner.scan_modules())

    @staticmethod
    def dependents_of(name: str, *, enabled_only: bool = False) -> List[str]:
        """直接下游（声明依赖本模块的模块名）。"""
        return deps_mod.dependents_of(
            name, scanner.scan_modules(), enabled_only=enabled_only
        )

    @staticmethod
    def unmet_dependencies(name: str) -> List[UnmetDependency]:
        """启用前检查结果；空列表 = 可 enable。"""
        core_version = None
        try:
            from core.infra.project_context import ProjectContext

            core_version = ProjectContext.meta.core_version()
        except Exception:
            core_version = None
        return deps_mod.unmet_dependencies(
            name, scanner.scan_modules(), core_version=core_version
        )

    @staticmethod
    def preview_disable(name: str) -> Optional[DisablePreview]:
        """关闭预览：传递下游 + 本模块的逆拓扑关闭顺序。模块不存在 → None。"""
        return deps_mod.preview_disable(name, scanner.scan_modules(), enabled_only=True)

    @staticmethod
    def set_enabled(
        name: str,
        enabled: bool,
        *,
        cascade: bool = False,
    ) -> ModuleRecord:
        """改 custom 的 enabled。

        - ``enabled=True``：unmet → ``dependencies_unmet:…``
        - ``enabled=False`` 且存在启用中的下游：
          - ``cascade=False`` → ``cascade_required:a,b,…``（须先 preview 再带 cascade）
          - ``cascade=True`` → 按逆拓扑连带关闭下游，最后关本模块
        """
        key = str(name or "").strip()
        record = ModuleManager.get(key)
        if record is None:
            raise ValueError("module_not_found")
        if not record.can_disable:
            raise ValueError("module_not_custom")

        mapping = scanner.load_enabled_map()
        if enabled:
            unmet = ModuleManager.unmet_dependencies(key)
            if unmet:
                reasons = ",".join(f"{u.name}:{u.reason}" for u in unmet)
                raise ValueError(f"dependencies_unmet:{reasons}")
            mapping[key] = True
        else:
            preview = ModuleManager.preview_disable(key)
            if preview is None:
                raise ValueError("module_not_found")
            if preview.cascade and not cascade:
                raise ValueError("cascade_required:" + ",".join(preview.cascade))
            to_disable = list(preview.will_disable) if cascade else [key]
            for mod_name in to_disable:
                rec = ModuleManager.get(mod_name)
                if rec is None or not rec.can_disable:
                    continue
                mapping[mod_name] = False
        scanner.save_enabled_map(mapping)

        updated = ModuleManager.get(key)
        if updated is None:
            raise ValueError("module_not_found")
        return updated


__all__ = ["ModuleManager"]
