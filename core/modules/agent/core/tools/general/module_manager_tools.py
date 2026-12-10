"""custom 模块清单 / 开关：薄封装 ModuleManager。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.infra.module_manager import ModuleManager


def list_custom_modules(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """列出 package=custom 的代码模块（不含 typed 投影），供 data_ext 选 module。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"enabled_only"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    enabled_only = bool(args.get("enabled_only", False))
    rows: List[Dict[str, Any]] = []
    try:
        for rec in ModuleManager.list_modules():
            if rec.package != "custom":
                continue
            if rec.typed_kind:
                continue
            if str(rec.name).startswith("_invalid:"):
                continue
            if enabled_only and not (rec.enabled and rec.health == "ok"):
                continue
            rows.append(
                {
                    "name": rec.name,
                    "display_title": rec.display_title or rec.name,
                    "version": rec.version,
                    "enabled": bool(rec.enabled),
                    "health": rec.health,
                    "can_disable": bool(rec.can_disable),
                    "description": (rec.description or "")[:160],
                }
            )
    except Exception as exc:
        return {"ok": False, "error": f"无法列出模块: {exc}"}
    rows.sort(key=lambda r: str(r.get("name") or ""))
    return {
        "ok": True,
        "modules": rows,
        "count": len(rows),
        "note": (
            "建表/契约/数据源须传已启用的 name 作 module。"
            "未启用先 set_module_enabled；关模块前可 preview_disable。"
        ),
    }


def preview_disable_module(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """关闭预览：将连带关掉哪些下游。"""
    args = arguments if isinstance(arguments, dict) else {}
    name = str(args.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    extra = set(args) - {"name"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    try:
        preview = ModuleManager.preview_disable(name)
    except Exception as exc:
        return {"ok": False, "name": name, "error": f"预览失败: {exc}"}
    if preview is None:
        return {"ok": False, "name": name, "error": "找不到该模块"}
    data = preview.to_dict()
    return {
        "ok": True,
        "name": name,
        "preview": data,
        "note": (
            "若 requires_confirm，关闭时须 cascade=true，并先征得用户同意连带关闭列表。"
            if data.get("requires_confirm")
            else "无启用中的下游，可直接关闭。"
        ),
    }


def set_module_enabled(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """启用或关闭 custom / typed 模块。core 包拒绝。"""
    args = arguments if isinstance(arguments, dict) else {}
    name = str(args.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    if "is_enabled" not in args:
        return {"ok": False, "error": "需要 is_enabled（true/false）"}
    is_enabled = bool(args.get("is_enabled"))
    cascade = bool(args.get("cascade", False))
    extra = set(args) - {"name", "is_enabled", "cascade"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    if not is_enabled and not cascade:
        try:
            preview = ModuleManager.preview_disable(name)
        except Exception:
            preview = None
        if preview is not None and preview.cascade:
            return {
                "ok": False,
                "name": name,
                "outcome": "cascade_required",
                "preview": preview.to_dict(),
                "error": (
                    "关闭会连带禁用下游模块："
                    + ", ".join(preview.cascade)
                    + "。征得同意后传 cascade=true。"
                ),
            }

    try:
        rec = ModuleManager.set_enabled(name, is_enabled, cascade=cascade)
    except ValueError as exc:
        msg = str(exc)
        return {
            "ok": False,
            "name": name,
            "error": msg,
            "note": (
                "dependencies_unmet：先启用依赖。"
                if msg.startswith("dependencies_unmet")
                else "module_not_custom：不能改 core 模块。"
                if msg.startswith("module_not_custom")
                else None
            ),
        }
    except Exception as exc:
        return {"ok": False, "name": name, "error": f"开关失败: {exc}"}

    return {
        "ok": True,
        "name": rec.name,
        "is_enabled": bool(rec.enabled),
        "health": rec.health,
        "package": rec.package,
        "message": ("已启用" if rec.enabled else "已关闭") + f"模块 {rec.name}",
        "note": "开关后建扩展前请再 list_custom_modules 确认 enabled。",
    }
