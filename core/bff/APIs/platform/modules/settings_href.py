"""模块 catalog → 设置页入口（路由或锚点）。

仅「已暴露到设置 UI」的模块才有 href；有 conf 文件 ≠ 有入口。
"""

from __future__ import annotations

from typing import Dict

# 官方面板归属（模块主责 / 强相关）。槽位贡献者的 SETTINGS_SECTION 会再合并进来。
_OFFICIAL_MODULE_SETTINGS_HREF: Dict[str, str] = {
    "infra.membership": "/settings/membership",
    "infra.setup": "/settings/system",
    "infra.updater": "/settings/system",
    "infra.db": "/settings/database",
    "infra.ai": "/settings/ai",
    "modules.agent": "/settings/agent",
    "modules.agent_legacy": "/settings/agent",
    "infra.trace": "/settings/feedback",
}


def module_settings_href_map() -> Dict[str, str]:
    """name → `/settings/...` 或带 `#锚点` 的路径。"""
    out = dict(_OFFICIAL_MODULE_SETTINGS_HREF)
    try:
        from core.bff.APIs.platform.modules.contributors import _load_contributors
    except Exception:
        return out
    for contrib in _load_contributors():
        name = str(getattr(contrib, "MODULE_NAME", "") or "").strip()
        section = str(getattr(contrib, "SETTINGS_SECTION", "") or "").strip()
        if not name or not section:
            continue
        out[name] = f"/settings/{section}"
    return out


__all__ = ["module_settings_href_map"]
