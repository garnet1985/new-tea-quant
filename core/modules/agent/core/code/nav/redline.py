"""nav/redline：先看 A 计数，再选 chain。"""

from __future__ import annotations

from core.modules.agent.core.code.intents.redline.classify import (
    BRANCH_A,
    BRANCH_B,
    classify_branch,
    is_insist,
)
from core.modules.agent.core.code.intents.redline.state import should_hard_refuse_a

CHAIN_HARD = "redline/hard_refuse"
CHAIN_GUIDE_A = "redline/guide_a"
CHAIN_GUIDE_B = "redline/guide_b"


def route(text: str, *, session_id: str) -> str:
    """返回 chain id。"""
    raw = str(text or "").strip()
    if is_insist(raw):
        return CHAIN_HARD
    branch = classify_branch(raw)
    if branch == BRANCH_A and should_hard_refuse_a(session_id):
        return CHAIN_HARD
    if branch == BRANCH_A:
        return CHAIN_GUIDE_A
    return CHAIN_GUIDE_B
