"""把标签 ``settings.is_enabled`` 投影到 ModuleManager（typed 适配器）。"""

from __future__ import annotations

from pathlib import Path
from typing import List

from core.infra.module_manager import ModuleManager
from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core.typed_registry import typed_module_name
from core.modules.tag import Tag
from core.modules.tag.core.services.artifact_ops import TagArtifactOps

KIND = "tag"


def _record_for(info: dict) -> ModuleRecord | None:
    key = str(info.get("key") or "").strip()
    if not key:
        return None
    folder = str(info.get("folder") or "").strip()
    root = Path(folder) if folder else Path(".")
    title = str(info.get("display_name") or "").strip() or key
    return ModuleRecord(
        name=typed_module_name(KIND, key),
        package="custom",
        group="tag",
        version="",
        min_compatible_core="",
        description=title,
        display_title=title,
        root=root,
        enabled=bool(info.get("is_enabled")),
        can_disable=True,
        health="ok",
        typed_kind=KIND,
        typed_key=key,
    )


class TagTypedBackend:
    kind = KIND

    def list_records(self) -> List[ModuleRecord]:
        out: List[ModuleRecord] = []
        for info in Tag.list_tag_infos(enabled_only=False):
            rec = _record_for(info)
            if rec is not None:
                out.append(rec)
        return out

    def is_enabled(self, key: str) -> bool:
        info = Tag.get_tag_info(key, enabled_only=False)
        if not info:
            return False
        return bool(info.get("is_enabled"))

    def set_enabled(self, key: str, enabled: bool) -> ModuleRecord:
        TagArtifactOps.set_is_enabled(key, bool(enabled))
        info = Tag.get_tag_info(key, enabled_only=False)
        if not info:
            raise ValueError("module_not_found")
        rec = _record_for(info)
        if rec is None:
            raise ValueError("module_not_found")
        return rec


def wire_module_manager() -> None:
    ModuleManager.register_typed_backend(TagTypedBackend())


__all__ = ["KIND", "wire_module_manager", "TagTypedBackend"]
