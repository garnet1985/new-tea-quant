"""从用户话猜测策略 / 标签目录 key（写盘前的弱默认）。"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from core.modules.strategy import Strategy

_EXPLICIT_KEY = re.compile(
    r"(?:key\s*[=：:]\s*|策略\s*(?:名|key|目录|路径)?\s*[=：:]\s*|"
    r"标签\s*(?:名|key|目录)?\s*[=：:]\s*)"
    r"([a-zA-Z][a-zA-Z0-9_]*(?:/[a-zA-Z][a-zA-Z0-9_]*)*)",
    re.I,
)
_PATHISH = re.compile(
    r"\b([a-zA-Z][a-zA-Z0-9_]*/[a-zA-Z][a-zA-Z0-9_]*(?:/[a-zA-Z][a-zA-Z0-9_]*)*)\b"
)
_HINTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"双均|均线交叉|金叉|死叉|ma\s*交叉", re.I), "ma_cross"),
    (re.compile(r"均线|moving\s*average|\bma\b", re.I), "ma"),
    (re.compile(r"动量|momentum", re.I), "momentum"),
    (re.compile(r"\brsi\b|相对强弱", re.I), "rsi"),
    (re.compile(r"突破|breakout", re.I), "breakout"),
    (re.compile(r"反转|mean\s*reversion|回归", re.I), "mean_reversion"),
)


def guess_strategy_key(text: str, *, fallback_prefix: str = "draft") -> str:
    """显式 key > 路径形态 > 话术提示 → ``userspace/.../strategies/<key>`` 合法名。"""
    raw = str(text or "").strip()
    if not raw:
        return _stamp(fallback_prefix)
    m = _EXPLICIT_KEY.search(raw)
    if m:
        key = m.group(1).strip().strip("/")
        if Strategy.is_valid_path(key):
            return key
    m = _PATHISH.search(raw)
    if m:
        key = m.group(1).strip().strip("/")
        if Strategy.is_valid_path(key):
            return key
    for pat, slug in _HINTS:
        if pat.search(raw):
            key = f"{fallback_prefix}/{slug}"
            if Strategy.is_valid_path(key):
                return key
    return _stamp(fallback_prefix)


def guess_tag_key(text: str, *, fallback_prefix: str = "draft_tag") -> str:
    raw = str(text or "").strip()
    if not raw:
        return _stamp(fallback_prefix, flat=True)
    m = _EXPLICIT_KEY.search(raw)
    if m:
        key = m.group(1).strip().strip("/").replace("/", "_")
        if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", key):
            return key
    for pat, slug in _HINTS:
        if pat.search(raw):
            return f"{fallback_prefix}_{slug}"
    return _stamp(fallback_prefix, flat=True)


def _stamp(prefix: str, *, flat: bool = False) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    if flat:
        key = f"{prefix}_{ts}"
    else:
        key = f"{prefix}/{ts}"
    if Strategy.is_valid_path(key) or flat:
        return key
    return f"draft_{ts}"
