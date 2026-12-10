"""check_scan_readiness：扫描门禁与单策略就绪（只读）。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.code.tools.strategy._strategy_key import parse_strategy_key
from core.modules.strategy import Strategy


def check_scan_readiness(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """返回全局数据门禁；若带 key 再附该策略工作台就绪摘要。"""
    args = dict(arguments or {})
    key_raw = args.get("key")
    extra = set(args) - {"key"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    block = str(Strategy.scan_block_reason(demo=False) or "").strip()
    out: Dict[str, Any] = {
        "ok": True,
        "can_scan_data": not bool(block),
        "block_reason": block,
        "note": (
            "若 block_reason 非空：用白话告诉用户为何扫不了，并问是否先更新数据；"
            "用户同意后再 start_data_renew，完成后再 start_strategy_job job=scan。"
            "不要擅自全量 renew，也不要静默开扫。"
            if block
            else "数据门禁已通过。开扫前仍须策略已启用且通过校验。"
        ),
    }
    if key_raw is None or key_raw == "":
        return out

    parsed = parse_strategy_key({"key": key_raw}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    try:
        ready = Strategy.scan_readiness(parsed, demo=False)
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
