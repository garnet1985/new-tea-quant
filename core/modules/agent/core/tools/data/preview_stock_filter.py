"""preview_stock_filter：干跑 stock_list_filter，返回命中数量与样本。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_manager import DataManager

_DIMS = frozenset({"area", "industry", "board", "market", "list_status"})


def preview_stock_filter(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """按 include/exclude 过滤本机股票池，只返回数量与少量样本 id。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"include", "exclude", "sample_limit"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    include = args.get("include")
    exclude = args.get("exclude")
    if include is None and exclude is None:
        return {
            "ok": False,
            "error": "至少提供 include 或 exclude（对象：维度→字符串数组）",
        }
    err = _validate_side(include, "include")
    if err:
        return err
    err = _validate_side(exclude, "exclude")
    if err:
        return err

    sample_limit = args.get("sample_limit", 12)
    try:
        sample_n = int(sample_limit)
    except (TypeError, ValueError):
        return {"ok": False, "error": "sample_limit 须为整数"}
    sample_n = max(0, min(sample_n, 50))

    try:
        ids: List[str] = DataManager().stock.list.filter_ids(
            include=include if isinstance(include, Mapping) else None,
            exclude=exclude if isinstance(exclude, Mapping) else None,
        )
    except Exception as exc:
        return {"ok": False, "error": f"过滤失败: {exc}"}

    return {
        "ok": True,
        "count": len(ids),
        "sample_ids": ids[:sample_n],
        "include": include or {},
        "exclude": exclude or {},
        "note": (
            "这是本机股票池干跑结果，不是荐股。"
            "写入 settings 时用同样的 include/exclude；"
            "测试计划默认随机约 300 只需用户明示全市场。"
        ),
    }


def _validate_side(raw: Any, label: str) -> Dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        return {"ok": False, "error": f"{label} 须为对象（维度→数组）"}
    for dim, values in raw.items():
        key = str(dim or "").strip()
        if key not in _DIMS:
            return {
                "ok": False,
                "error": f"{label} 维度无效: {key}，允许 {sorted(_DIMS)}",
            }
        if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
            return {"ok": False, "error": f"{label}.{key} 须为字符串数组"}
    return None
