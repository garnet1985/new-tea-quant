"""槽位 / catalog 出站文案：对 ui 树与模块清单做 Locale.t。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.infra.locale import Locale
from core.infra.locale.constants import TRANSLATABLE_UI_KEYS, missing_message_key


def _translate_ui(node: Any) -> Any:
    if isinstance(node, list):
        return [_translate_ui(item) for item in node]
    if not isinstance(node, dict):
        return node
    out: Dict[str, Any] = {}
    for key, value in node.items():
        if key in TRANSLATABLE_UI_KEYS and isinstance(value, str):
            out[key] = Locale.t(value)
        elif key == "children":
            out[key] = _translate_ui(value)
        else:
            out[key] = value
    return out


def translate_slot_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    translated: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        if "ui" in row:
            row["ui"] = _translate_ui(row["ui"])
        translated.append(row)
    return translated


def _t_or_fallback(key: str, fallback: Optional[str]) -> Optional[str]:
    """有词条用译文；缺词条回落 module_info 原文（不露出 ⟪key⟫）。"""
    token = str(key or "").strip()
    if not token:
        return fallback
    text = Locale.t(token)
    if text == missing_message_key(token):
        return fallback
    return text


def translate_catalog_modules(modules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """catalog 出站：locale 标题/描述 + ``settings_href``（有暴露的设置入口）。"""
    from core.bff.APIs.platform.modules.settings_href import module_settings_href_map

    href_map = module_settings_href_map()
    out: List[Dict[str, Any]] = []
    for mod in modules:
        if not isinstance(mod, dict):
            continue
        row = dict(mod)
        name = str(row.get("name") or "").strip()
        if name:
            title_key = f"{name}.module_title"
            desc_key = f"{name}.module_description"
            title = _t_or_fallback(title_key, row.get("display_title"))
            desc = _t_or_fallback(desc_key, row.get("description"))
            if title is not None:
                row["display_title"] = title
            if desc is not None:
                row["description"] = desc
            href = href_map.get(name)
            if href:
                row["settings_href"] = href
            else:
                row.pop("settings_href", None)
        out.append(row)
    return out


__all__ = ["translate_slot_items", "translate_catalog_modules"]
