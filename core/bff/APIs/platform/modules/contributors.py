"""设置页槽位贡献：声明式 yaml 发现 + 可选显式 Python 贡献者。"""

from __future__ import annotations

from typing import Any, Dict, List, Protocol, Sequence

from .slot_manifest import manifest_content_items, manifest_nav_items


class SettingsSlotContributor(Protocol):
    def settings_nav_items(self) -> List[Dict[str, Any]]: ...

    def settings_content_items(self, section: str) -> List[Dict[str, Any]]: ...


def _load_python_contributors() -> Sequence[SettingsSlotContributor]:
    """显式 Python 贡献者（动态值 / 尚未迁 yaml 的核心模块）。

    产品默认不挂内部 tunables；``infra.ai.slots`` 仍保留供日后产品化，此处不登记。
    """
    return ()


def _contributor_enabled(contrib: SettingsSlotContributor) -> bool:
    from core.infra.module_manager import ModuleManager

    name = str(getattr(contrib, "MODULE_NAME", "") or "").strip()
    if not name:
        return True
    return ModuleManager.is_available(name)


def collect_nav_items() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = list(manifest_nav_items())
    for contrib in _load_python_contributors():
        if not _contributor_enabled(contrib):
            continue
        try:
            chunk = contrib.settings_nav_items() or []
        except Exception:
            continue
        if isinstance(chunk, list):
            items.extend(chunk)
    return _sort_items(items)


def collect_content_items(section: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = list(manifest_content_items(section))
    for contrib in _load_python_contributors():
        if not _contributor_enabled(contrib):
            continue
        try:
            chunk = contrib.settings_content_items(section) or []
        except Exception:
            continue
        if isinstance(chunk, list):
            items.extend(chunk)
    return _sort_items(items)


def _sort_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def key(it: Dict[str, Any]) -> tuple:
        order = it.get("order")
        try:
            o = int(order)
        except (TypeError, ValueError):
            o = 0
        return (o, str(it.get("module") or ""), str(it.get("id") or ""))

    return sorted(items, key=key)
