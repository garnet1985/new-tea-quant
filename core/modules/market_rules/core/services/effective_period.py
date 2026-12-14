"""规则条目的生效区间。未写日期的条目一直有效。"""

from __future__ import annotations

from typing import Any, Mapping


def norm_ymd(value: Any) -> str:
    raw = str(value or "").strip().replace("-", "").replace("/", "")
    if len(raw) >= 8 and raw[:8].isdigit():
        return raw[:8]
    return ""


def effective_on(item: Mapping[str, Any], as_of: str) -> bool:
    """``as_of`` 为空时只保留尚未截止的条目（当前规则）。

    ``effective_from`` / ``effective_until`` 均为含当日的 ``YYYYMMDD``。
    """
    start = norm_ymd(item.get("effective_from"))
    until = norm_ymd(item.get("effective_until"))
    day = norm_ymd(as_of)
    if not day:
        return not until
    if start and day < start:
        return False
    if until and day > until:
        return False
    return True


__all__ = ["effective_on", "norm_ymd"]
