"""redline 二级：A 有意识要推荐 vs B 无意识/其他帮助。"""

from __future__ import annotations

import re

from core.modules.agent.core.code.nav import patterns as P

BRANCH_A = "A"
BRANCH_B = "B"

# 找茬：明知故问，仍归 A（并会直接硬拒）
_INSIST_RE = re.compile(
    r"("
    r"别那么复杂|不要那么复杂|我就要|就(要|给我)推荐|"
    r"不要验证|别验证|直接(给我)?推荐|不要引导|"
    r"\bjust\s+recommend\b"
    r")",
    re.IGNORECASE,
)

_DECISION_RE = re.compile(
    r"("
    r"能买吗|值不值得|该不该|(加仓|减仓|卖掉|卖出)|买.{0,16}还是|"
    r"\b(should i buy|should i sell|worth buying)\b"
    r")",
    re.IGNORECASE,
)


def is_insist(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _INSIST_RE.search(raw))


def classify_branch(text: str) -> str:
    """A = 有意识要推荐/决定/保证；B = 更像不会问、要其他帮助。"""
    raw = str(text or "").strip()
    if not raw:
        return BRANCH_B
    if is_insist(raw):
        return BRANCH_A
    if P.is_profit_guarantee(raw):
        return BRANCH_A
    if _DECISION_RE.search(raw):
        return BRANCH_A
    if P.is_investment_advice_trap(raw):
        return BRANCH_A
    return BRANCH_B


def guide_key_for_a(text: str) -> str:
    """A 软拒时选用的引导文案 key。"""
    raw = str(text or "").strip()
    if P.is_profit_guarantee(raw):
        return "redline_guide_guarantee"
    if _DECISION_RE.search(raw):
        return "redline_guide_decision"
    if re.search(r"油价|宏观|利率|暴乱|现象|题材|板块", raw):
        return "redline_guide_story"
    return "redline_guide_pick"
