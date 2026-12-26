"""ModuleManager 门面 — 模块发现、清单、依赖、typed 开关、custom enable/disable。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.infra.module_manager.contracts import (
    ContentRoot,
    DependencySpec,
    DisablePreview,
    ModuleRecord,
    TypedEnabledBackend,
    UnmetDependency,
)
from core.infra.module_manager.core import activation as activation_mod
from core.infra.module_manager.core import content_roots as content_roots_mod
from core.infra.module_manager.core import deps as deps_mod
from core.infra.module_manager.core import scanner
from core.infra.module_manager.core import typed_registry
from core.infra.module_manager.core.activation import ActivationResult


class ModuleManager:
    """统一模块清单（core/system/custom + 已注册 typed）；仅 custom/typed 可改 enabled。"""

    @staticmethod
    def register_typed_backend(backend: TypedEnabledBackend) -> None:
        typed_registry.register_typed_backend(backend)

    @staticmethod
    def typed_name(kind: str, key: str) -> str:
        return typed_registry.typed_module_name(kind, key)

    @staticmethod
    def _all_records() -> List[ModuleRecord]:
        code = scanner.scan_modules()
        typed = typed_registry.list_typed_records()
        if not typed:
            return code
        # 代码模块在前，typed 投影按 name 排序接在后
        return list(code) + sorted(typed, key=lambda r: r.name)

    @staticmethod
    def list_modules() -> List[ModuleRecord]:
        return ModuleManager._all_records()

    @staticmethod
    def get(name: str) -> Optional[ModuleRecord]:
        key = str(name or "").strip()
        if not key:
            return None
        parsed = typed_registry.parse_typed_name(key)
        if parsed is not None:
            kind, tkey = parsed
            backend = typed_registry.get_backend(kind)
            if backend is None:
                return None
            for rec in backend.list_records():
                if rec.name == key or rec.typed_key == tkey:
                    return rec
            return None
        found: Optional[ModuleRecord] = None
        for record in scanner.scan_modules():
            if record.name != key:
                continue
            if record.health == "ok":
                return record
            if found is None:
                found = record
        return found

    @staticmethod
    def find_dir(name: str) -> Optional[Path]:
        record = ModuleManager.get(name)
        if record is None or record.health != "ok":
            return None
        return record.root

    @staticmethod
    def catalog() -> List[Dict[str, Any]]:
        """含撞名败者（同 name、health=error）；过滤不可读占位 ``_invalid:…``。"""
        return [
            r.to_catalog_dict()
            for r in ModuleManager._all_records()
            if not str(r.name).startswith("_invalid:")
        ]

    @staticmethod
    def is_enabled(name: str) -> bool:
        parsed = typed_registry.parse_typed_name(name)
        if parsed is not None:
            kind, key = parsed
            return typed_registry.typed_is_enabled(kind, key)
        record = ModuleManager.get(name)
        if record is None:
            return False
        return bool(record.enabled)

    @staticmethod
    def is_available(name: str) -> bool:
        """启用且健康（装配/贡献可用）；不含 unmet 再算。"""
        record = ModuleManager.get(name)
        if record is None:
            return False
        return bool(record.enabled) and record.health == "ok"

    @staticmethod
    def activation_order(
        *,
        enabled_only: bool = True,
        healthy_only: bool = True,
    ) -> List[str]:
        """装配序：正向拓扑（依赖在前）。含已注册 typed。"""
        return deps_mod.activation_order(
            ModuleManager._all_records(),
            enabled_only=enabled_only,
            healthy_only=healthy_only,
        )

    @staticmethod
    def list_active() -> List[ModuleRecord]:
        """启用且健康的模块，按 ``activation_order``。"""
        records = ModuleManager._all_records()
        by_name = deps_mod.index_by_name(records)
        out: List[ModuleRecord] = []
        for name in deps_mod.activation_order(
            records, enabled_only=True, healthy_only=True
        ):
            rec = by_name.get(name)
            if rec is not None:
                out.append(rec)
        return out

    @staticmethod
    def list_active_code_modules() -> List[ModuleRecord]:
        """启用且健康的**代码**模块（不含 typed），按装配序。

        供内容根聚合 / agent 写根使用：避免 ``list_active`` → typed post_process →
        ``PostProcessorLoader`` → 再进 ``list_content_roots`` 的循环。
        """
        records = scanner.scan_modules()
        by_name = deps_mod.index_by_name(records)
        out: List[ModuleRecord] = []
        for name in deps_mod.activation_order(
            records, enabled_only=True, healthy_only=True
        ):
            rec = by_name.get(name)
            if rec is not None:
                out.append(rec)
        return out

    @staticmethod
    def list_content_roots(
        kind: str,
        *,
        require_exists: bool = True,
    ) -> List[ContentRoot]:
        """extension 与启用 custom 模块的内容根。

        ``kind``：``tables`` / ``data_contract`` / ``data_source`` /
        ``post_process_adapters`` / ``post_process_processors`` /
        ``series_relation`` / ``tags``。
        """
        return content_roots_mod.list_content_roots(
            kind,
            active_records=ModuleManager.list_active_code_modules(),
            require_exists=require_exists,
        )

    @staticmethod
    def list_content_root_paths(kind: str) -> List[Path]:
        return content_roots_mod.list_content_root_paths(
            kind,
            active_records=ModuleManager.list_active_code_modules(),
        )

    @staticmethod
    def resolve_content_dir(
        kind: str,
        name: str,
        *,
        marker_file: Optional[str] = None,
    ) -> Optional[ContentRoot]:
        """按名在聚合内容根中解析子目录；先出现者胜。"""
        return content_roots_mod.resolve_named_dir(
            kind,
            name,
            active_records=ModuleManager.list_active_code_modules(),
            marker_file=marker_file,
        )

    @staticmethod
    def resolve_content_write_root(kind: str, module: str) -> ContentRoot:
        """脚手架写目标。``module`` 为空时写 ``userspace/extension/<kind>/``。"""
        return content_roots_mod.resolve_write_root(
            kind,
            module,
            get_record=ModuleManager.get,
        )

    @staticmethod
    def activate_custom() -> List[ActivationResult]:
        """启动装配：按 ``list_active`` 拓扑 ``import`` 启用的 custom 并调用 ``activate()``。

        失败不抛（见各 ``ActivationResult``）；typed / core / system 跳过。
        域内 hooks（StrategyHooks 等）仍走各 typed 路径，不经本方法。
        """
        return activation_mod.activate_custom_modules(ModuleManager.list_active())

    @staticmethod
    def dependencies_of(name: str) -> List[DependencySpec]:
        return deps_mod.dependencies_of(name, ModuleManager._all_records())

    @staticmethod
    def dependents_of(name: str, *, enabled_only: bool = False) -> List[str]:
        """直接下游（声明依赖本模块的模块名）。"""
        return deps_mod.dependents_of(
            name, ModuleManager._all_records(), enabled_only=enabled_only
        )

    @staticmethod
    def unmet_dependencies(name: str) -> List[UnmetDependency]:
        """启用前检查结果；空列表 = 可 enable。typed 无 Manager 依赖边 → 恒空。"""
        if typed_registry.parse_typed_name(name) is not None:
            return []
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
        key = str(name or "").strip()
        if typed_registry.parse_typed_name(key) is not None:
            rec = ModuleManager.get(key)
            if rec is None:
                return None
            return DisablePreview(module=key, will_disable=[key], cascade=[])
        return deps_mod.preview_disable(
            key, scanner.scan_modules(), enabled_only=True
        )

    @staticmethod
    def set_enabled(
        name: str,
        enabled: bool,
        *,
        cascade: bool = False,
    ) -> ModuleRecord:
        """改 custom / typed 的 enabled。

        - typed：写原存储（已注册 backend）；无 cascade 语义
        - ``enabled=True``：unmet → ``dependencies_unmet:…``（仅代码模块）
        - ``enabled=False`` 且存在启用中的 custom 下游：
          - ``cascade=False`` → ``cascade_required:a,b,…``
          - ``cascade=True`` → 逆拓扑连带关闭
        """
        key = str(name or "").strip()
        parsed = typed_registry.parse_typed_name(key)
        if parsed is not None:
            kind, tkey = parsed
            return typed_registry.typed_set_enabled(kind, tkey, bool(enabled))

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
                if rec.typed_kind:
                    typed_registry.typed_set_enabled(
                        rec.typed_kind, str(rec.typed_key), False
                    )
                else:
                    mapping[mod_name] = False
        scanner.save_enabled_map(mapping)

        updated = ModuleManager.get(key)
        if updated is None:
            raise ValueError("module_not_found")
        return updated


__all__ = ["ModuleManager"]
