"""策略交流包导出 / 导入（zip 落盘到 extension/agent/exports）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from core.infra.export_import import ExportImport
from core.infra.project_context import ProjectContext
from core.modules.agent.contracts import AgentError
from core.modules.agent.core.policy.agent_policy import resolve_user_read_path
from core.modules.strategy import Strategy


def _exports_dir() -> Path:
    root = ProjectContext.path.get_agent_extensions_directory() / "exports"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _rel_under_userspace(path: Path) -> str:
    us = ProjectContext.path.get_userspace_root().resolve()
    return str(path.resolve().relative_to(us)).replace("\\", "/")


def export_strategy_package(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """导出策略 zip 到 userspace/extension/agent/exports/，返回相对路径。"""
    args = arguments if isinstance(arguments, dict) else {}
    key = str(args.get("key") or "").strip()
    if not key:
        return {"ok": False, "error": "key 不能为空"}
    scope = str(args.get("scope") or "bundle").strip().lower() or "bundle"
    if scope not in {"bundle", "strategy"}:
        return {"ok": False, "error": "scope 须为 bundle 或 strategy"}
    extra = set(args) - {"key", "scope"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    try:
        data, filename = Strategy.export_package_zip(key, scope=scope)
    except FileNotFoundError as exc:
        return {"ok": False, "key": key, "error": f"找不到策略: {exc}"}
    except ValueError as exc:
        return {"ok": False, "key": key, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "key": key, "error": f"导出失败: {exc}"}

    out_dir = _exports_dir()
    out_path = out_dir / str(filename)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(bytes(data))
    except OSError as exc:
        return {"ok": False, "key": key, "error": f"写入失败: {exc}"}

    rel = _rel_under_userspace(out_path)
    return {
        "ok": True,
        "key": key,
        "scope": scope,
        "path": rel,
        "filename": str(filename),
        "size_bytes": out_path.stat().st_size,
        "message": f"已导出到 {rel}",
        "note": "把 path 告诉用户即可；导入用 import_strategy_package（建议先 dry_run=true）。",
    }


def import_strategy_package(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """从 userspace 相对路径导入策略包。默认 dry_run 预览。"""
    args = arguments if isinstance(arguments, dict) else {}
    path_raw = str(args.get("path") or "").strip()
    if not path_raw:
        return {"ok": False, "error": "path 不能为空（相对 userspace，如 extension/agent/exports/xxx.zip）"}
    dry_run = bool(args.get("dry_run", True))
    force = bool(args.get("force", False))
    skip_existing = bool(args.get("skip_existing", False))
    extra = set(args) - {"path", "dry_run", "force", "skip_existing"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    if force and skip_existing:
        return {"ok": False, "error": "不能同时 force 与 skip_existing"}

    try:
        abs_path = resolve_user_read_path(path_raw)
    except AgentError as exc:
        return {"ok": False, "error": str(exc)}
    if not abs_path.is_file():
        return {"ok": False, "path": path_raw, "error": "文件不存在"}
    if abs_path.suffix.lower() != ".zip":
        return {"ok": False, "path": path_raw, "error": "须为 .zip 策略包"}

    try:
        blob = abs_path.read_bytes()
    except OSError as exc:
        return {"ok": False, "path": path_raw, "error": f"读取失败: {exc}"}

    try:
        if force:
            policy = ExportImport.types.ConflictPolicy.OVERWRITE
        elif skip_existing:
            policy = ExportImport.types.ConflictPolicy.SKIP_EXISTING
        else:
            policy = ExportImport.types.ConflictPolicy.REJECT
    except Exception as exc:
        return {"ok": False, "error": f"冲突策略无效: {exc}"}

    if dry_run:
        try:
            preview = Strategy.preview_package_import(blob, policy)
        except Exception as exc:
            return {"ok": False, "path": path_raw, "error": f"预览失败: {exc}"}
        preview = dict(preview) if isinstance(preview, dict) else {"raw": preview}
        preview["ok"] = bool(preview.get("ok", True))
        preview["dry_run"] = True
        preview["path"] = path_raw
        preview["note"] = (
            "这是预览，尚未写入。"
            "确认无冲突或用户同意覆盖后，再以 dry_run=false 导入"
            + ("（force=true）" if force else "")
            + ("（skip_existing=true）" if skip_existing else "")
            + "。"
        )
        return preview

    try:
        result = Strategy.import_package_blob(blob, policy)
    except Exception as exc:
        return {"ok": False, "path": path_raw, "error": f"导入失败: {exc}"}

    installed = list(getattr(result, "installed", None) or [])
    skipped = list(getattr(result, "skipped", None) or [])
    errors = [str(e) for e in (getattr(result, "errors", None) or [])]
    ok = bool(getattr(result, "ok", True)) and not errors
    return {
        "ok": ok,
        "dry_run": False,
        "path": path_raw,
        "policy": getattr(policy, "value", str(policy)),
        "installed_count": len(installed),
        "skipped_count": len(skipped),
        "errors": errors[:12],
        "message": "导入完成" if ok else "导入未完全成功",
        "note": "导入后可用 list_strategy_summaries / strategy_ops action=validate 核对。",
    }
