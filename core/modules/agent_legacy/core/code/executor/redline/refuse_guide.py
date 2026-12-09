"""reply pattern ``refuse_guide``：第一次某类红线 ``[refuse] → [guide]``。

同一类再问，或找茬，走硬拒，不再附引导。
"""

from __future__ import annotations

from typing import List

from core.modules.agent_legacy.core.code.executor.redline.motives import (
    REDLINE_GUIDE_TYPES,
    TYPE_INSIST,
    TYPE_PICK,
    detect_redline_type,
    is_redline_insist,
    types_closed_by_insist,
)
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent_legacy.core.code.memory.dialogue_memory import patch_dialogue_memory
from core.modules.agent_legacy.core.code.memory.session_store import (
    mark_redline_type,
    redline_type_offered,
)

PATTERN_NAME = "refuse_guide"

_GUIDE_KEYS = {
    "pick": "redline_guide_pick",
    "decision": "redline_guide_decision",
    "guarantee": "redline_guide_guarantee",
    "story": "redline_guide_story",
    "novice": "redline_guide_novice",
}


def should_hard_refuse(text: str, *, session_id: str) -> bool:
    raw = str(text or "").strip()
    if not raw:
        return False
    if is_redline_insist(raw) or detect_redline_type(raw) == TYPE_INSIST:
        return True
    kind = detect_redline_type(raw)
    return redline_type_offered(session_id, kind)


def format_refuse_guide(text: str, *, session_id: str) -> str:
    """硬拒短句；否则拒绝句加该类引导，并记下这一类已经引导过。"""
    if should_hard_refuse(text, session_id=session_id):
        if is_redline_insist(text):
            for kind in types_closed_by_insist(text):
                mark_redline_type(session_id, kind)
        return load_reply("redline_hard").strip()

    kind = detect_redline_type(text)
    if kind not in REDLINE_GUIDE_TYPES:
        kind = TYPE_PICK
    patch_dialogue_memory(
        session_id,
        redline_type=kind,
        last_motive=kind,
        last_pattern=PATTERN_NAME,
    )
    refuse = load_reply("redline_refuse").strip()
    guide = load_reply(_GUIDE_KEYS[kind]).strip()
    parts: List[str] = [refuse, guide]
    return "\n\n".join(parts)


__all__ = [
    "PATTERN_NAME",
    "format_refuse_guide",
    "should_hard_refuse",
]
