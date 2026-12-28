"""把 PostProcessor ``is_enabled`` 投影到 ModuleManager（typed 适配器）。"""

from __future__ import annotations

from pathlib import Path
from typing import List

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core.typed_registry import typed_module_name
from core.modules.post_process.core.post_processor_loader import PostProcessorLoader
from core.modules.post_process.core import post_processor_writer as writer

KIND = "post_process"


def _record_for(key: str) -> ModuleRecord | None:
    definition = PostProcessorLoader.load(key)
    if definition is None:
        return None
    path = PostProcessorLoader.resolve_path(key)
    root = path.parent if path is not None else Path(".")
    title = str(definition.name or "").strip() or key
    return ModuleRecord(
        name=typed_module_name(KIND, key),
        package="custom",
        group="post_process",
        version="",
        min_compatible_core="",
        description=title,
        display_title=title,
        root=root,
        enabled=bool(definition.is_enabled),
        can_disable=True,
        health="ok",
        typed_kind=KIND,
        typed_key=key,
    )


class PostProcessTypedBackend:
    kind = KIND

    def list_records(self) -> List[ModuleRecord]:
        out: List[ModuleRecord] = []
        for key in PostProcessorLoader.list_keys():
            rec = _record_for(key)
            if rec is not None:
                out.append(rec)
        return out

    def is_enabled(self, key: str) -> bool:
        definition = PostProcessorLoader.load(key)
        if definition is None:
            return False
        return bool(definition.is_enabled)

    def set_enabled(self, key: str, enabled: bool) -> ModuleRecord:
        writer.set_enabled(key, bool(enabled))
        rec = _record_for(key)
        if rec is None:
            raise ValueError("module_not_found")
        return rec


def wire_module_manager() -> None:
    """向 ModuleManager 注册 post_process typed backend（可重复调用）。"""
    ModuleManager.register_typed_backend(PostProcessTypedBackend())


__all__ = ["KIND", "wire_module_manager", "PostProcessTypedBackend"]
