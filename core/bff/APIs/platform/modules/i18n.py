"""槽位出站文案：对 ui 树常见字段做 Locale.t。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.infra.locale import Locale
from core.infra.locale.constants import TRANSLATABLE_UI_KEYS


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


__all__ = ["translate_slot_items"]
