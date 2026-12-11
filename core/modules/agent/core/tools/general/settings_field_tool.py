"""核验策略 settings 根字段：是否仍生效、是否已迁出/忽略、下一步去哪查。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.strategy.core.engines.shared.services.strategy_settings.execute_fp_whitelist import (
    EXECUTE_SETTINGS_FIELDS,
    NON_EXECUTE_SETTINGS_FIELDS,
)

# 加载时剥掉或明确不再生效的根字段 → 真正 SSOT 提示（勿为每个字段写专用 wiki）
_STRIPPED_OR_MOVED: Dict[str, Dict[str, str]] = {
    "fees": {
        "status": "ignored",
        "summary": "已从策略 settings 迁出；加载时会被忽略并剥掉，改它不影响回测扣费。",
        "ssot": "market_rules.costs.fee_components",
        "next_tools": "search_files(root=module_doc, module=market_rules) → read_file(root=module_doc, path=USER_GUIDE.md)",
    },
    "analysis": {
        "status": "retired",
        "summary": "已退役；旧 settings 残留加载时会被剥掉。",
        "ssot": "",
        "next_tools": "search_knowledge(scope=wiki) / search_files root=module_doc 确认替代能力",
    },
}

# 仍属 settings、但不进 execute_fp 的根块（产品配置仍有效）
_ACTIVE_NON_EXECUTE = frozenset(
    {
        "meta",
        "is_enabled",
        "scanner",
        "enumerator",
        "price_simulator",
    }
)


def lookup_settings_field(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """查策略 settings 某字段是否仍在 settings 生效；不在则给出迁出/未知与下一步检索提示。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"field"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    raw = args.get("field")
    if not isinstance(raw, str) or not raw.strip():
        return {"ok": False, "error": "field 不能为空（如 fees、goal、market_id）"}
    field = _norm_field(raw)
    if not field:
        return {"ok": False, "error": "field 无效"}

    top = field.split(".", 1)[0]
    nested = field if "." in field else ""

    moved = _STRIPPED_OR_MOVED.get(top)
    if moved is not None:
        return {
            "ok": True,
            "field": field,
            "top_level": top,
            "in_settings": False,
            "status": moved["status"],
            "summary": moved["summary"],
            "ssot": moved["ssot"],
            "next": (
                "先如实告诉用户：该字段不在生效的策略 settings 里。"
                f" 再按提示查真正来源：{moved['next_tools']}"
            ),
            "note": "勿凭记忆编造旧语义；以本结果 + 后续模块/wiki 工具为准。",
        }

    if top in EXECUTE_SETTINGS_FIELDS:
        return _active_hit(
            field=field,
            top=top,
            nested=nested,
            role="execute",
            summary="仍是策略 settings 的有效功能块（进入执行身份）。",
        )

    if top in _ACTIVE_NON_EXECUTE or top in NON_EXECUTE_SETTINGS_FIELDS:
        return _active_hit(
            field=field,
            top=top,
            nested=nested,
            role="settings",
            summary="仍是策略 settings 的配置块（不一定进执行指纹）。",
        )

    return {
        "ok": True,
        "field": field,
        "top_level": top,
        "in_settings": False,
        "status": "unknown",
        "summary": (
            f"未识别为当前策略 settings 根字段（已知有效："
            f"{', '.join(sorted(EXECUTE_SETTINGS_FIELDS | _ACTIVE_NON_EXECUTE))}）。"
        ),
        "ssot": "",
        "next": (
            "先告诉用户：策略 settings 里没有这个生效字段。"
            " 再 search_knowledge（scope=wiki 或 index）/ search_files root=module_doc 查它实际落在哪。"
        ),
        "note": "不要把用户策略文件里的历史残留当成框架仍支持的配置。",
    }


def _active_hit(
    *,
    field: str,
    top: str,
    nested: str,
    role: str,
    summary: str,
) -> Dict[str, Any]:
    next_hint = (
        "用 search_knowledge(scope=wiki) 查 config_strategy_settings 等说明书；"
        "不够再 search_files(root=module_doc, module=strategy) 或 search_knowledge(scope=index)。"
    )
    if nested:
        next_hint = (
            f"根块 `{top}` 有效；子路径 `{nested}` 的细节请 search_knowledge(scope=wiki) / "
            "read 说明书对应小节，不要凭记忆编字段含义。"
        )
    return {
        "ok": True,
        "field": field,
        "top_level": top,
        "in_settings": True,
        "status": "active",
        "role": role,
        "summary": summary,
        "ssot": f"strategy settings.{top}",
        "next": next_hint,
        "note": "存在 ≠ 已读懂；继续用 wiki/模块文档核字段细节。",
    }


def _norm_field(value: str) -> str:
    name = value.strip().lstrip("/").replace("\\", "/").replace(" ", "")
    if not name or ".." in name:
        return ""
    parts = [p for p in name.replace("/", ".").split(".") if p]
    if not parts:
        return ""
    for part in parts:
        if not all(ch.isalnum() or ch == "_" for ch in part):
            return ""
    return ".".join(parts)
