"""读本机 NTQ / 模块版本声明（禁止凭记忆报版本号）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

# …/tools/general → parents[5]=core（仓库 core/）
_CORE_ROOT = Path(__file__).resolve().parents[5]
_SYSTEM_JSON = _CORE_ROOT / "system.json"
_MODULES_ROOT = _CORE_ROOT / "modules"


def lookup_product_version(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """返回 core/system.json 的产品版本；可选附带某模块 module_info.version。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"module"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    product = _read_system_json()
    if product is None:
        return {"ok": False, "error": "读不到 core/system.json"}

    out: Dict[str, Any] = {
        "ok": True,
        "product_version": product.get("version"),
        "min_upgrade_from": product.get("min_upgrade_from"),
        "release_date": product.get("release_date"),
        "source": "core/system.json",
        "note": (
            "这是本机仓库/安装树里的声明版本。"
            "模块版本另见各 module_info.yaml，与产品 version 不必相同。"
        ),
    }

    raw_mod = args.get("module")
    if raw_mod is not None:
        module = _norm_module(raw_mod)
        if not module:
            return {"ok": False, "error": "module 无效（如 agent、strategy）"}
        mod_info = _read_module_info(module)
        if mod_info is None:
            out["module"] = module
            out["module_error"] = f"找不到或无法解析 modules/{module}/module_info.yaml"
        else:
            out["module"] = module
            out["module_version"] = mod_info.get("version")
            out["module_min_compatible_core"] = mod_info.get("min_compatible_core")
            out["module_source"] = f"core/modules/{module}/module_info.yaml"
    return out


def _read_system_json() -> Optional[Dict[str, Any]]:
    path = _SYSTEM_JSON.resolve()
    try:
        path.relative_to(_CORE_ROOT.resolve())
    except ValueError:
        return None
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _read_module_info(module: str) -> Optional[Dict[str, Any]]:
    path = (_MODULES_ROOT / module / "module_info.yaml").resolve()
    try:
        path.relative_to(_MODULES_ROOT.resolve())
    except ValueError:
        return None
    if not path.is_file():
        return None
    try:
        import yaml  # type: ignore
    except ImportError:
        return _parse_module_info_lite(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, Exception):
        return None
    return data if isinstance(data, dict) else None


def _parse_module_info_lite(path: Path) -> Optional[Dict[str, Any]]:
    """无 PyYAML 时只抽顶层 version / min_compatible_core。"""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    out: Dict[str, Any] = {}
    for line in text.splitlines():
        if line.startswith("version:"):
            out["version"] = line.split(":", 1)[1].strip().strip("'\"")
        elif line.startswith("min_compatible_core:"):
            out["min_compatible_core"] = line.split(":", 1)[1].strip().strip("'\"")
        if "version" in out and "min_compatible_core" in out:
            break
    return out or None


def _norm_module(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    name = value.strip().lstrip("/").replace("\\", "/")
    if "/" in name or ".." in name or not name:
        return ""
    if not all(ch.isalnum() or ch == "_" for ch in name):
        return ""
    return name
