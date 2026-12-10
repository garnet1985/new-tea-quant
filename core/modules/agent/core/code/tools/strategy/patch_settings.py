"""patch_strategy_settings：用 JSON 片段浅合并 settings，避免整文件重写。"""

from __future__ import annotations

import json
from typing import Any, Dict

from core.modules.agent.core.code.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.strategy import Strategy


def patch_strategy_settings(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """浅合并 settings 顶层键（与 write_strategy_files 的 settings 合并语义一致）。"""
    args = dict(arguments or {})
    extra = set(args) - {"key", "patch"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    parsed = parse_strategy_key({"key": args.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _rel = located
    if not folder.is_dir():
        return {"ok": False, "key": parsed, "error": f"策略不存在: {parsed}"}

    patch = args.get("patch")
    if not isinstance(patch, dict) or not patch:
        return {
            "ok": False,
            "error": "patch 须为非空对象（顶层 settings 键，如 goal、simulation、data）",
        }
    if "is_enabled" in patch and patch.get("is_enabled") is not True:
        return {
            "ok": False,
            "error": "请用 strategy_ops action=enable 改启用状态，不要在 patch 里关 is_enabled",
        }

    # JSON + apply_settings_patch 内 _python_literals 转 True/False/None
    body = "settings = " + json.dumps(patch, ensure_ascii=False) + "\n"
    out = Strategy.apply_settings_patch(key=parsed, settings_py=body)
    if not out.get("ok"):
        return {
            "ok": False,
            "key": parsed,
            "error": str(out.get("error") or "合并失败"),
        }
    return {
        "ok": True,
        "key": parsed,
        "patched_keys": sorted(str(k) for k in patch.keys()),
        "files": out.get("files") or ["settings.py"],
        "note": (
            "已浅合并 settings 顶层键（嵌套块整体替换该顶层键）。"
            "接着 strategy_ops action=validate；通过前不要 start_*。"
        ),
    }
