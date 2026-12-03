"""已登记的设置页槽位贡献者（v1 显式列表；Manager 落地后改发现）。"""

from __future__ import annotations

from typing import Any, Dict, List, Protocol, Sequence


class SettingsSlotContributor(Protocol):
    def settings_nav_items(self) -> List[Dict[str, Any]]: ...

    def settings_content_items(self, section: str) -> List[Dict[str, Any]]: ...


def _load_contributors() -> Sequence[SettingsSlotContributor]:
    # 仅登记确有必要进设置页的贡献；内部 tunables（job_pipeline/progress/trace）不挂槽。
    from core.infra.ai import slots as ai_slots

    return (ai_slots,)


def _contributor_enabled(contrib: SettingsSlotContributor) -> bool:
    from core.infra.module_manager import ModuleManager

    name = str(getattr(contrib, "MODULE_NAME", "") or "").strip()
    if not name:
        return True
    return ModuleManager.is_enabled(name)


def collect_nav_items() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for contrib in _load_contributors():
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
    items: List[Dict[str, Any]] = []
    for contrib in _load_contributors():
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
