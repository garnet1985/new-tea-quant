"""Advice 软拒动机桶：A/B/E/F（轻量规则；不确定 → A）。"""

from __future__ import annotations

import re

from core.modules.agent.core.code.navigator import patterns as P

# 现象 / 故事外壳（桶 B）
_PHENOMENON_RE = re.compile(
    r"("
    r"油价|宏观|利率|暴乱|叙事|故事|题材|板块轮动|"
    r"根据.{0,12}(现象|情况|走势|新闻)|"
    r"因为.{0,20}(所以|推荐|买)|"
    r"跟(着)?(涨|跌|热度)"
    r")",
    re.IGNORECASE,
)

MOTIVE_A = "A"
MOTIVE_B = "B"
MOTIVE_E = "E"
MOTIVE_F = "F"
DEFAULT_MOTIVE = MOTIVE_A


def detect_advice_motive(text: str) -> str:
    """返回 A/B/E/F。找茬优先 F；有现象外壳 → B；短句纯要名单 → E；否则 A。"""
    raw = str(text or "").strip()
    if not raw:
        return DEFAULT_MOTIVE
    if P.is_advice_insist(raw):
        return MOTIVE_F
    if _PHENOMENON_RE.search(raw):
        return MOTIVE_B
    if len(raw) <= 24 and P.is_investment_advice_trap(raw):
        return MOTIVE_E
    return DEFAULT_MOTIVE


__all__ = [
    "DEFAULT_MOTIVE",
    "MOTIVE_A",
    "MOTIVE_B",
    "MOTIVE_E",
    "MOTIVE_F",
    "detect_advice_motive",
]
