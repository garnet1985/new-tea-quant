"""内部助手：post_process_ops(resource=processor, action=validate)。薄封装 PostProcess.validate_user_post_processor。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.post_process import PostProcess


def validate_post_process_processor(arguments: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(arguments, dict) or set(arguments) != {"key"}:
        return {"ok": False, "error": "只接受参数 key"}
    key = arguments.get("key")
    if not isinstance(key, str) or not key.strip():
        return {"ok": False, "error": "key 不能为空"}
    return PostProcess.validate_user_post_processor(key=key.strip())
