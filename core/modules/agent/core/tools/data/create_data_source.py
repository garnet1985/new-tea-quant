"""内部助手：data_ext_ops(resource=data_source, action=create)。薄封装 DataSourceManager.scaffold_user_handler。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.data_source import DataSourceManager


def create_data_source(arguments: Dict[str, Any]) -> Dict[str, Any]:
    args = dict(arguments or {})
    key = args.get("key")
    if not isinstance(key, str) or not key.strip():
        return {"ok": False, "error": "key 不能为空"}
    module = args.get("module")
    if not isinstance(module, str) or not module.strip():
        return {
            "ok": False,
            "error": "module 不能为空（写入指定启用的 custom 模块 data_source/）",
        }
    hooks = args.get("hooks_class_name")
    if hooks is not None and not isinstance(hooks, str):
        return {"ok": False, "error": "hooks_class_name 须为字符串"}
    extra = set(args) - {"key", "module", "hooks_class_name"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    return DataSourceManager.scaffold_user_handler(
        key=key.strip(),
        module=module.strip(),
        hooks_class_name=hooks.strip() if isinstance(hooks, str) and hooks.strip() else None,
    )
