"""内部助手：post_process_ops(resource=adapter, action=create)。薄封装 PostProcess.scaffold_user_adapter。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.post_process import PostProcess


def create_post_process_adapter(arguments: Dict[str, Any]) -> Dict[str, Any]:
    args = dict(arguments or {})
    name = args.get("name")
    if not isinstance(name, str) or not name.strip():
        return {"ok": False, "error": "name 不能为空"}
    module = args.get("module")
    if not isinstance(module, str) or not module.strip():
        return {
            "ok": False,
            "error": "module 不能为空（写入指定启用的 custom 模块 post_process/adapters）",
        }
    display_name = args.get("display_name", "")
    if display_name is None:
        display_name = ""
    if not isinstance(display_name, str):
        return {"ok": False, "error": "display_name 须为字符串"}
    extra = set(args) - {"name", "module", "display_name"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    return PostProcess.scaffold_user_adapter(
        name=name.strip(),
        module=module.strip(),
        display_name=display_name.strip(),
    )
