"""工具结果 / 消息里的结构在 json.dumps 前去掉 LocalizedText 等不可序列化值。"""

from __future__ import annotations

import json
from typing import Any


def jsonable(value: Any) -> Any:
    """递归收成 JSON 可序列化结构（LocalizedText → 当前语言字符串）。"""
    try:
        from core.infra.locale import resolve_localized

        value = resolve_localized(value)
    except Exception:
        pass
    return _fallback_jsonable(value)


def dumps_json(value: Any, *, ensure_ascii: bool = False, **kwargs: Any) -> str:
    return json.dumps(jsonable(value), ensure_ascii=ensure_ascii, **kwargs)


def _fallback_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _fallback_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_fallback_jsonable(v) for v in value]
    if hasattr(value, "resolve") and callable(getattr(value, "resolve")):
        try:
            return str(value.resolve())
        except Exception:
            return str(value)
    return str(value)
