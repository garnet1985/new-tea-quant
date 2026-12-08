"""动态加载 userspace PostProcess adapter（内部）。

只从启用 custom 模块 ``post_process/adapters/`` 发现（见 CUSTOM_MODULE_CONTENT）。
"""

from __future__ import annotations

import importlib
import inspect
from pathlib import Path
from typing import List, Optional, Tuple, Type, TYPE_CHECKING

from core.infra.module_manager import (
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    ModuleManager,
)
from core.infra.module_manager.core.activation import custom_import_name
from core.infra.module_manager.core.content_roots import relative_userspace_path

if TYPE_CHECKING:
    from core.modules.post_process.core.base_adapter import BaseAdapter


class AdapterLoader:
    """按约定路径加载 ``BaseAdapter`` 子类。"""

    @staticmethod
    def module_path(adapter_name: str) -> str:
        """解析实际 import 路径；找不到则空串。"""
        resolved = AdapterLoader.resolve_import_paths(adapter_name)
        return resolved[0][0] if resolved else ""

    @staticmethod
    def settings_module_path(adapter_name: str) -> str:
        resolved = AdapterLoader.resolve_import_paths(adapter_name)
        return resolved[0][1] if resolved else ""

    @staticmethod
    def resolve_import_paths(
        adapter_name: str,
    ) -> List[Tuple[str, str]]:
        """``[(adapter_import, settings_import), ...]``；按发现序，通常取首个。"""
        name = str(adapter_name or "").strip()
        if not name:
            return []
        hit = ModuleManager.resolve_content_dir(
            CONTENT_KIND_POST_PROCESS_ADAPTERS,
            name,
            marker_file="adapter.py",
        )
        if hit is None or hit.module is None:
            return []
        # …/<module>/post_process/adapters/<name>
        module_root = hit.path.parent.parent.parent
        import_base = custom_import_name(module_root)
        if not import_base:
            return []
        base = f"{import_base}.post_process.adapters.{name}"
        return [(f"{base}.adapter", f"{base}.settings")]

    @staticmethod
    def adapter_directory(adapter_name: str) -> Optional[Path]:
        hit = ModuleManager.resolve_content_dir(
            CONTENT_KIND_POST_PROCESS_ADAPTERS,
            str(adapter_name or "").strip(),
            marker_file="adapter.py",
        )
        return None if hit is None else hit.path

    @staticmethod
    def find_adapter_class(module: object) -> Optional[Type["BaseAdapter"]]:
        from core.modules.post_process.core.base_adapter import BaseAdapter

        for _, obj in inspect.getmembers(module):
            if (
                inspect.isclass(obj)
                and issubclass(obj, BaseAdapter)
                and obj is not BaseAdapter
            ):
                return obj
        return None

    @staticmethod
    def load_class(adapter_name: str) -> Optional[Type["BaseAdapter"]]:
        name = str(adapter_name or "").strip()
        if not name:
            return None
        for adapter_import, _ in AdapterLoader.resolve_import_paths(name):
            try:
                module = importlib.import_module(adapter_import)
            except Exception:
                continue
            found = AdapterLoader.find_adapter_class(module)
            if found is not None:
                return found
        return None

    @staticmethod
    def list_names() -> List[str]:
        names: List[str] = []
        seen: set[str] = set()
        for root in ModuleManager.list_content_roots(
            CONTENT_KIND_POST_PROCESS_ADAPTERS
        ):
            if not root.path.is_dir():
                continue
            for child in sorted(root.path.iterdir()):
                if not child.is_dir():
                    continue
                if child.name.startswith(("_", ".")):
                    continue
                if child.name in seen:
                    continue
                if (child / "adapter.py").is_file():
                    seen.add(child.name)
                    names.append(child.name)
        return names

    @staticmethod
    def load_default_config(adapter_name: str) -> dict:
        name = str(adapter_name or "").strip()
        if not name:
            return {}
        for _, settings_import in AdapterLoader.resolve_import_paths(name):
            try:
                module = importlib.import_module(settings_import)
            except ModuleNotFoundError:
                continue
            except Exception:
                continue
            if hasattr(module, "settings") and isinstance(module.settings, dict):
                return dict(module.settings)
            if hasattr(module, "config") and isinstance(module.config, dict):
                return dict(module.config)
        return {}

    @staticmethod
    def describe_location(adapter_name: str) -> Optional[str]:
        directory = AdapterLoader.adapter_directory(adapter_name)
        if directory is None:
            return None
        return relative_userspace_path(directory)


__all__ = ["AdapterLoader"]
