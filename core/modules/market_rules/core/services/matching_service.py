#!/usr/bin/env python3
"""股票代码匹配服务：统一 ``id_pattern`` 正则（另可有 description / priority）。"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Pattern

# 进程内缓存已编译正则（统一 IGNORECASE）
_COMPILED: Dict[str, Pattern[str]] = {}
_FLAGS = re.IGNORECASE


class MatchingService:
    """股票代码匹配服务。

    身份匹配 SSOT：``matching.id_pattern``，对完整 ``stock_id`` 做 ``search``（IGNORECASE）。

    约定写法（可读性靠 ``description``，不靠字段名）：
    - 板块前缀：``^688``、``^(300|301)``
    - 交易所后缀：``\\.HK$``
    - 可选 ``priority``（越大越先）；缺省按 pattern 字符串长度

    时段匹配仍用 ``match_on: data_period``，不走本服务。
    """

    @staticmethod
    def normalize_stock_id(stock_id: str) -> str:
        return str(stock_id or "").strip().upper()

    @staticmethod
    def compile_pattern(pattern: str) -> Optional[Pattern[str]]:
        text = str(pattern or "").strip()
        if not text:
            return None
        cached = _COMPILED.get(text)
        if cached is not None:
            return cached
        try:
            compiled = re.compile(text, _FLAGS)
        except re.error:
            return None
        _COMPILED[text] = compiled
        return compiled

    @staticmethod
    def id_pattern_of(matching: Dict[str, Any]) -> str:
        if not isinstance(matching, dict):
            return ""
        return str(matching.get("id_pattern") or "").strip()

    @staticmethod
    def match_stock_id(stock_id: str, matching: Dict[str, Any]) -> bool:
        """``id_pattern`` 是否命中完整 ``stock_id``（大小写不敏感）。"""
        if not isinstance(matching, dict) or not matching:
            return False
        pattern = MatchingService.id_pattern_of(matching)
        if not pattern:
            return False
        compiled = MatchingService.compile_pattern(pattern)
        if compiled is None:
            return False
        sid = MatchingService.normalize_stock_id(stock_id)
        if not sid:
            return False
        return compiled.search(sid) is not None

    @staticmethod
    def matching_rank(matching: Dict[str, Any]) -> int:
        """排序权重：显式 ``priority``，否则 ``id_pattern`` 长度（越长越优先）。"""
        if not isinstance(matching, dict):
            return 0
        if matching.get("priority") is not None:
            try:
                return int(matching.get("priority"))
            except (TypeError, ValueError):
                return 0
        return len(MatchingService.id_pattern_of(matching))


__all__ = ["MatchingService"]
