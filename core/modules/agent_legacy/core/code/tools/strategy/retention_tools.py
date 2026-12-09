"""删除指定回测版本 / 清理旧扫描日（诚实、需确认语义由 prompt 约束）。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent_legacy.core.code.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.strategy import Strategy


def delete_strategy_version(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """删除一个主 version 及其归因/滚动挂件；不改 settings。"""
    args = dict(arguments or {})
    extra = set(args) - {"key", "version_id", "confirm"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    if not bool(args.get("confirm")):
        return {
            "ok": False,
            "error": "删除不可恢复。征得用户同意后传 confirm=true。",
            "outcome": "confirm_required",
        }
    parsed = parse_strategy_key({"key": args.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    version = str(args.get("version_id") or "").strip()
    if not version:
        return {"ok": False, "error": "version_id 不能为空（如 3 或 v3）"}
    try:
        out = Strategy.delete_simulation_version(parsed, version)
    except Exception as exc:
        return {"ok": False, "key": parsed, "error": f"删除失败: {exc}"}
    if isinstance(out, dict) and out.get("ok") is False:
        return {"ok": False, "key": parsed, "error": str(out.get("error") or out)}
    return {
        "ok": True,
        "key": parsed,
        "version_id": version,
        "result": out if isinstance(out, dict) else {"raw": str(out)},
        "message": f"已删除版本 {version} 的回测产物（settings 未改）。",
        "note": "不要声称还保留该版本报告。",
    }


def prune_strategy_scans(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """按 retention 清理旧扫描日目录。"""
    args = dict(arguments or {})
    extra = set(args) - {"key", "max_versions", "confirm"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    if not bool(args.get("confirm")):
        return {
            "ok": False,
            "error": "会删旧扫描日产物。征得同意后传 confirm=true。",
            "outcome": "confirm_required",
        }
    parsed = parse_strategy_key({"key": args.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    max_versions = args.get("max_versions")
    kwargs: Dict[str, Any] = {}
    if max_versions is not None:
        try:
            kwargs["max_versions"] = int(max_versions)
        except (TypeError, ValueError):
            return {"ok": False, "error": "max_versions 须为整数"}
    try:
        out = Strategy.prune_scan_results(parsed, **kwargs)
    except Exception as exc:
        return {"ok": False, "key": parsed, "error": f"清理失败: {exc}"}
    return {
        "ok": True,
        "key": parsed,
        "result": out if isinstance(out, dict) else {"raw": str(out)},
        "message": "已按保留策略清理旧扫描日。",
    }
