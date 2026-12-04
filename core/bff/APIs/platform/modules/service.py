"""Modules 协议服务：槽位聚合；catalog / enabled 走 ModuleManager。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.bff.constants.http import API_VERSION
from core.infra.module_manager import ModuleManager

from .contributors import collect_content_items, collect_nav_items
from .i18n import translate_slot_items

SLOT_SETTINGS_NAV = "settings_nav"
SLOT_SETTINGS_CONTENT = "settings_content"
KNOWN_SLOTS = frozenset({SLOT_SETTINGS_NAV, SLOT_SETTINGS_CONTENT})


def slot_payload(slot_id: str, *, section: Optional[str] = None) -> Dict[str, Any]:
    sid = str(slot_id or "").strip()
    if sid not in KNOWN_SLOTS:
        raise ValueError(f"unknown_slot:{sid}")
    if sid == SLOT_SETTINGS_CONTENT:
        sec = str(section or "").strip()
        if not sec:
            raise ValueError("section_required")
        items = translate_slot_items(collect_content_items(sec))
        return {
            "api_version": 1,
            "slot_id": sid,
            "section": sec,
            "items": items,
        }
    items = translate_slot_items(collect_nav_items())
    return {
        "api_version": 1,
        "slot_id": sid,
        "items": items,
    }



def catalog_payload() -> Dict[str, Any]:
    return {
        "api_version": 1,
        "bff_api": API_VERSION,
        "modules": ModuleManager.catalog(),
    }


def set_enabled_payload(module_name: str, enabled: bool) -> Dict[str, Any]:
    record = ModuleManager.set_enabled(module_name, enabled)
    # 启用/禁用会改变 catalog.load_messages 的合并范围；清 Locale 缓存以免旧文案残留
    from core.infra.locale import Locale

    Locale.reload()
    return {
        "api_version": 1,
        "module": record.to_catalog_dict(),
    }
