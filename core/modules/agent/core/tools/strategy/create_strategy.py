"""create_strategy：薄封装 Strategy.scaffold_from_template。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.strategy import Strategy


def create_strategy(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """新建策略。参数校验在信道；建目录与 meta.key 对齐在 Facade。"""
    parsed = parse_strategy_key(arguments, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    _dest, relative = located
    out = Strategy.scaffold_from_template(parsed)
    if not out.get("ok"):
        err = _short_create_error(str(out.get("error") or ""), relative)
        # 目录已在：幂等成功。否则模型会反复 create→ok:false，撞连击闸却像「无报错空转」。
        if err.startswith("目标已存在"):
            return {
                "ok": True,
                "already_done": True,
                "key": parsed,
                "path": relative,
                "action": "create",
                "note": (
                    "目录已存在，跳过 create。"
                    "下一步 strategy_ops action=write（或 patch）→ validate → start_strategy_job；"
                    "禁止再 create。"
                ),
            }
        return {"ok": False, "error": err}
    return {
        "ok": True,
        "key": out.get("key") or parsed,
        "path": out.get("path") or relative,
        "files": list(out.get("files") or ["strategy.py", "settings.py"]),
        "note": str(out.get("note") or ""),
    }


def _short_create_error(message: str, relative: str) -> str:
    text = message.strip()
    if text.startswith("目标已存在"):
        return f"目标已存在: {relative}"
    if "模板目录不存在" in text or "策略模板不存在" in text:
        return "策略模板不存在: system/templates/strategies/empty_strategy"
    return text
