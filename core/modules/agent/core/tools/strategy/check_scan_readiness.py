"""check_scan_readiness：扫描门禁与单策略就绪（只读）。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.tools.strategy._strategy_key import parse_strategy_key
from core.modules.strategy import Strategy


def check_scan_readiness(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """返回全局数据门禁；若带 key 再附该策略工作台就绪摘要。"""
    args = dict(arguments or {})
    key_raw = args.get("key")
    extra = set(args) - {"key"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    demo = bool(Strategy.scan_default_demo())
    block = str(Strategy.scan_block_reason(demo=demo) or "").strip()
    strict_block = str(Strategy.scan_block_reason(demo=False) or "").strip()
    out: Dict[str, Any] = {
        "ok": True,
        "default_demo": demo,
        "can_scan_data": not bool(block),
        "block_reason": block,
        "strict_ok": not bool(strict_block),
        "strict_block": strict_block,
        "note": (
            "用白话说明为什么这次不能扫。点名要严格但数据没对齐时，可以改演示或先更新；不要擅自更新，也不要改用另一种模式开扫。"
            if block
            else "默认档可以扫描。非 pro 默认演示；数据已对齐时，用户可以改用严格模式。"
        ),
    }
    if key_raw is None or key_raw == "":
        return out

    parsed = parse_strategy_key({"key": key_raw}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    try:
        ready = Strategy.scan_readiness(parsed, demo=demo)
    except Exception as exc:
        return {
            **out,
            "key": parsed,
            "ok": False,
            "error": f"无法读取策略扫描就绪: {exc}",
        }
    if not isinstance(ready, dict):
        ready = {}
    out["key"] = parsed
    out["strategy_can_scan"] = bool(ready.get("can_scan"))
    out["strategy_block_reason"] = str(ready.get("block_reason") or "").strip()
    out["primary_action"] = str(ready.get("primary_action") or "")
    if ready.get("has_report") is not None:
        out["has_report"] = bool(ready.get("has_report"))
    return out
