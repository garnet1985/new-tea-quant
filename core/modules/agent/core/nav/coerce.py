"""计划 action 纠偏：旧名 / 误标 → 合法粗 action（confirm 不作 root）。"""

from __future__ import annotations

import re

from core.modules.agent.core.nav import patterns as P

_RESUME_RE = re.compile(
    r"^(继续(上一步|刚才|之前|刚才那步|做)?|接着(做|干|来)?|下一步(呢|啊|吧)?)$"
)


def coerce_plan_action(action: str, text: str = "") -> str:
    """把解析到的 action 收成合法粗类。``confirm`` 静默改写，不作 root。"""
    key = str(action or "").strip()
    if key in {"general_chat", "general-chat", "chitchat"}:
        return "chat"
    if key == "out_of_scope":
        return "unknown"
    if key == "confirm":
        return _remap_confirm(text)
    return key


def _remap_confirm(text: str) -> str:
    """误标 confirm → 按话术落到真实粗 action。"""
    raw = str(text or "").strip()
    if not raw:
        return "unknown"
    if _RESUME_RE.fullmatch(raw):
        return "resume"
    if P.force_work(raw):
        return "work"
    if P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw):
        return "search"
    if P.is_manual_question(raw) or P.is_strategy_ideas_question(raw):
        return "explain"
    if P.is_chatty(raw):
        return "chat"
    if P.is_product_identity_question(raw):
        return "identity"
    if "?" in raw or "？" in raw or re.search(r"(吗|呢|什么|怎么|如何)$", raw):
        return "explain"
    return "unknown"
