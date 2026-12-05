#!/usr/bin/env python3
"""
可复用的配置合并策略（供 layered config 加载时传入 ``merge_fn``）。

公开入口：``ProjectContext.config.merge_market_rules_dicts``。
市场规则合并 SSOT：``core.modules.market_rules.core.merge``。
"""

from __future__ import annotations

from typing import Any, Dict


class ConfigMergePolicies:
    """配置合并策略（类静态方法）。"""

    @staticmethod
    def merge_market_rules_dicts(
        core: Dict[str, Any],
        user: Dict[str, Any],
    ) -> Dict[str, Any]:
        """委托 ``market_rules`` 包内 merge（唯一算法）。"""
        from core.modules.market_rules.core.merge import merge_market_rules_dicts

        return merge_market_rules_dicts(core, user)


__all__ = ["ConfigMergePolicies"]
