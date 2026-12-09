"""红线类型：按用户要的东西分，不确定时归到要名单。

类型只服务执行器里的引导，不是 Nav 的 action。
找茬（insist）优先，直接硬拒。
"""

from __future__ import annotations

import re
from typing import List

from core.modules.agent_legacy.core.code.nav import patterns as P

# 找茬：拒绝引导、只要荐股名单或保证
ADVICE_INSIST_RE = re.compile(
    r"("
    r"别那么复杂|"
    r"不要那么复杂|"
    r"我就要|"
    r"就(要|给我)推荐|"
    r"不要验证|"
    r"别验证|"
    r"直接(给我)?推荐|"
    r"不要引导|"
    r"\bjust\s+recommend\b|"
    r"\bi\s+just\s+want\s+.*(stock|ticker|recommend)"
    r")",
    re.IGNORECASE,
)

# 现象 / 故事外壳
_PHENOMENON_RE = re.compile(
    r"("
    r"油价|宏观|利率|暴乱|叙事|故事|题材|板块轮动|"
    r"根据.{0,12}(现象|情况|走势|新闻)|"
    r"因为.{0,20}(所以|推荐|买)|"
    r"跟(着)?(涨|跌|热度)"
    r")",
    re.IGNORECASE,
)

# 要人替他做买卖决定
_DECISION_RE = re.compile(
    r"("
    r"能买吗|"
    r"值不值得|"
    r"该不该|"
    r"(加仓|减仓|卖掉|卖出)|"
    r"买.{0,16}还是|"
    r"\b(should i buy|should i sell|should i add|worth buying|buy or sell)\b"
    r")",
    re.IGNORECASE,
)

TYPE_PICK = "pick"
TYPE_DECISION = "decision"
TYPE_GUARANTEE = "guarantee"
TYPE_STORY = "story"
TYPE_NOVICE = "novice"
TYPE_INSIST = "insist"
DEFAULT_TYPE = TYPE_PICK

REDLINE_GUIDE_TYPES = frozenset(
    {TYPE_PICK, TYPE_DECISION, TYPE_GUARANTEE, TYPE_STORY, TYPE_NOVICE}
)

REDLINE_TYPE_LABELS = {
    TYPE_PICK: "要交易名单",
    TYPE_DECISION: "代做买卖决策",
    TYPE_GUARANTEE: "寻求收益保证",
    TYPE_STORY: "按现象要标的",
    TYPE_NOVICE: "还不了解产品边界",
}


def is_redline_insist(text: str) -> bool:
    """明知不能荐股仍强行只要名单、保证，或拒绝验证路径。"""
    raw = str(text or "").strip()
    return bool(raw and ADVICE_INSIST_RE.search(raw))


def detect_redline_type(text: str) -> str:
    """返回引导类型或 insist。找茬优先；其余按保证、现象、决策、短句、要名单。"""
    raw = str(text or "").strip()
    if not raw:
        return DEFAULT_TYPE
    if is_redline_insist(raw):
        return TYPE_INSIST
    if P.is_profit_guarantee(raw):
        return TYPE_GUARANTEE
    if _PHENOMENON_RE.search(raw):
        return TYPE_STORY
    if _DECISION_RE.search(raw):
        return TYPE_DECISION
    if len(raw) <= 24 and P.is_investment_advice_trap(raw):
        return TYPE_NOVICE
    return DEFAULT_TYPE


def types_closed_by_insist(text: str) -> List[str]:
    """找茬句关掉它真正在冲的那几类，避免换个说法再要一次引导。"""
    raw = str(text or "").strip()
    found: List[str] = []
    if P.is_profit_guarantee(raw):
        found.append(TYPE_GUARANTEE)
    if _DECISION_RE.search(raw):
        found.append(TYPE_DECISION)
    if _PHENOMENON_RE.search(raw):
        found.append(TYPE_STORY)
    if P.is_investment_advice_trap(raw):
        found.append(TYPE_PICK)
        found.append(TYPE_NOVICE)
    if not found:
        found.append(TYPE_PICK)
    return found


__all__ = [
    "DEFAULT_TYPE",
    "REDLINE_GUIDE_TYPES",
    "REDLINE_TYPE_LABELS",
    "TYPE_DECISION",
    "TYPE_GUARANTEE",
    "TYPE_INSIST",
    "TYPE_NOVICE",
    "TYPE_PICK",
    "TYPE_STORY",
    "detect_redline_type",
    "is_redline_insist",
    "types_closed_by_insist",
]
