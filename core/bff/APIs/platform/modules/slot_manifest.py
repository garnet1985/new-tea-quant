"""从模块 ``ui/settings_slots.yaml`` 发现设置页槽位贡献（声明式 DTO）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from core.infra.module_manager import ModuleManager

# 相对模块根；与 PROTOCOL settings_nav / settings_content 对齐
SETTINGS_SLOTS_REL = Path("ui") / "settings_slots.yaml"

# 与 FED ``SETTINGS_TABS.path`` 对齐：同 section 不重复贡献 nav（官方面板已占）
OFFICIAL_SETTINGS_SECTIONS = frozenset(
    {
        "membership",
        "modules",
        "system",
        "database",
        "ai",
        "agent",
        "data",
        "cache",
        "feedback",
    }
)


def _read_manifest(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _stamp_module(items: List[Any], module_name: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        item["module"] = str(item.get("module") or module_name)
        if not str(item.get("id") or "").strip():
            continue
        out.append(item)
    return out


def _nav_section(item: Dict[str, Any]) -> str:
    ui = item.get("ui") if isinstance(item.get("ui"), dict) else {}
    return str(ui.get("section") or "").strip()


def iter_active_manifests() -> List[tuple[str, Path, Dict[str, Any]]]:
    """``(module_name, manifest_path, data)``；仅启用且健康、有 yaml 的模块。"""
    found: List[tuple[str, Path, Dict[str, Any]]] = []
    for rec in ModuleManager.list_active():
        if str(rec.name).startswith("_invalid:"):
            continue
        path = Path(rec.root) / SETTINGS_SLOTS_REL
        data = _read_manifest(path)
        if data is None:
            continue
        found.append((rec.name, path, data))
    return found


def manifest_nav_items() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for name, _path, data in iter_active_manifests():
        raw = data.get("settings_nav")
        if not isinstance(raw, list):
            continue
        for item in _stamp_module(raw, name):
            section = _nav_section(item)
            if section and section in OFFICIAL_SETTINGS_SECTIONS:
                continue
            items.append(item)
    return items


def manifest_content_items(section: str) -> List[Dict[str, Any]]:
    sec = str(section or "").strip()
    if not sec:
        return []
    items: List[Dict[str, Any]] = []
    for name, _path, data in iter_active_manifests():
        block = data.get("settings_content")
        if not isinstance(block, dict):
            continue
        raw = block.get(sec)
        if not isinstance(raw, list):
            continue
        stamped = _stamp_module(raw, name)
        items.extend(_fill_conf_bind_values(stamped, name))
    return items


def _fill_conf_bind_values(
    items: List[Dict[str, Any]], module_name: str
) -> List[Dict[str, Any]]:
    """``meta.conf_bind`` 时用合并 conf 填 number/switch/select 等 ``value``。"""
    need = any(
        isinstance(it.get("meta"), dict) and it["meta"].get("conf_bind") for it in items
    )
    if not need:
        return items
    try:
        from .conf_store import ui_conf_view

        conf = ui_conf_view(module_name)
    except Exception:
        conf = {}
    if not isinstance(conf, dict):
        conf = {}

    out: List[Dict[str, Any]] = []
    for it in items:
        item = dict(it)
        meta = item.get("meta") if isinstance(item.get("meta"), dict) else {}
        if not meta.get("conf_bind"):
            out.append(item)
            continue
        ui = item.get("ui") if isinstance(item.get("ui"), dict) else {}
        item["ui"] = _apply_conf_to_ui(ui, conf)
        out.append(item)
    return out


_INPUT_TYPES = frozenset({"number", "switch", "select", "text_input"})


def _apply_conf_to_ui(ui: Dict[str, Any], conf: Dict[str, Any]) -> Dict[str, Any]:
    node = dict(ui)
    key = str(node.get("key") or "").strip()
    if key and key in conf and node.get("type") in _INPUT_TYPES:
        node["value"] = conf[key]
    children = node.get("children")
    if isinstance(children, list):
        node["children"] = [
            _apply_conf_to_ui(c, conf) if isinstance(c, dict) else c for c in children
        ]
    return node


__all__ = [
    "OFFICIAL_SETTINGS_SECTIONS",
    "SETTINGS_SLOTS_REL",
    "manifest_content_items",
    "manifest_nav_items",
]
