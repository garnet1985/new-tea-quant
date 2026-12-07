"""对话态记忆（M0）：会话内旗标与短草稿，投影给 Navigator / context。

Global / Task / Recent 见 STATE_AND_CONTEXT；本期只落对话态。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.conf.conf import (
    DEFAULT_SESSION_ID,
    DIALOGUE_IDEA_MAX_CHARS,
    DIALOGUE_MOTIVES,
    DIALOGUE_PATTERN_MAX_CHARS,
)

# state.json["dialogue"] 字段名（SSOT）
KEY_REDLINE_GUIDED = "redline_guided"
KEY_LAST_MOTIVE = "last_motive"
KEY_USER_IDEA_DRAFT = "user_idea_draft"
KEY_LAST_PATTERN = "last_pattern"


def empty_dialogue() -> Dict[str, Any]:
    return {
        KEY_REDLINE_GUIDED: False,
        KEY_LAST_MOTIVE: "",
        KEY_USER_IDEA_DRAFT: "",
        KEY_LAST_PATTERN: "",
    }


def normalize_dialogue(raw: Any) -> Dict[str, Any]:
    """任意输入 → 规范对话态字典。"""
    base = empty_dialogue()
    if not isinstance(raw, dict):
        return base
    base[KEY_REDLINE_GUIDED] = bool(raw.get(KEY_REDLINE_GUIDED))
    motive = str(raw.get(KEY_LAST_MOTIVE) or "").strip().upper()
    if motive in DIALOGUE_MOTIVES:
        base[KEY_LAST_MOTIVE] = motive
    base[KEY_USER_IDEA_DRAFT] = _clip(
        str(raw.get(KEY_USER_IDEA_DRAFT) or "").strip(),
        DIALOGUE_IDEA_MAX_CHARS,
    )
    base[KEY_LAST_PATTERN] = _clip(
        str(raw.get(KEY_LAST_PATTERN) or "").strip(),
        DIALOGUE_PATTERN_MAX_CHARS,
    )
    return base


def get_dialogue_memory(session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    from core.modules.agent.core.code.memory.session_store import load_state

    state = load_state(session_id)
    return normalize_dialogue(state.get("dialogue"))


def patch_dialogue_memory(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    redline_guided: Optional[bool] = None,
    last_motive: Optional[str] = None,
    user_idea_draft: Optional[str] = None,
    last_pattern: Optional[str] = None,
) -> Dict[str, Any]:
    """部分更新对话态；未传字段保持原值。返回规范后的对话态。"""
    from core.modules.agent.core.code.memory.session_store import load_state, save_state

    state = load_state(session_id)
    current = normalize_dialogue(state.get("dialogue"))
    if redline_guided is not None:
        current[KEY_REDLINE_GUIDED] = bool(redline_guided)
    if last_motive is not None:
        motive = str(last_motive or "").strip().upper()
        current[KEY_LAST_MOTIVE] = motive if motive in DIALOGUE_MOTIVES else ""
    if user_idea_draft is not None:
        current[KEY_USER_IDEA_DRAFT] = _clip(
            str(user_idea_draft or "").strip(),
            DIALOGUE_IDEA_MAX_CHARS,
        )
    if last_pattern is not None:
        current[KEY_LAST_PATTERN] = _clip(
            str(last_pattern or "").strip(),
            DIALOGUE_PATTERN_MAX_CHARS,
        )
    state["dialogue"] = current
    save_state(state, session_id)
    return current


def dialogue_projection(session_id: str = DEFAULT_SESSION_ID) -> str:
    """短投影块：给 Navigator classifier / context_block，非 transcript。"""
    d = get_dialogue_memory(session_id)
    lines: list[str] = []
    if d.get(KEY_REDLINE_GUIDED):
        lines.append("已软拒荐股并引导用户给出可验证想法")
    draft = str(d.get(KEY_USER_IDEA_DRAFT) or "").strip()
    if draft:
        lines.append(f"用户想法草稿：{draft}")
    motive = str(d.get(KEY_LAST_MOTIVE) or "").strip()
    if motive:
        lines.append(f"最近动机：{motive}")
    pattern = str(d.get(KEY_LAST_PATTERN) or "").strip()
    if pattern:
        lines.append(f"最近 pattern：{pattern}")
    if not lines:
        return ""
    return "对话态：\n" + "\n".join(f"- {item}" for item in lines)


def note_user_idea_if_guided(session_id: str, text: str) -> Optional[Dict[str, Any]]:
    """软拒引导后，用户进入 explain/work/advice 且非再要荐股 → 记下想法草稿。"""
    from core.modules.agent.core.code.executor.redline.motives import is_redline_insist
    from core.modules.agent.core.code.nav import patterns as P

    raw = str(text or "").strip()
    if not raw:
        return None
    mem = get_dialogue_memory(session_id)
    if not mem.get(KEY_REDLINE_GUIDED):
        return None
    if P.is_investment_advice_trap(raw) or is_redline_insist(raw):
        return None
    return patch_dialogue_memory(session_id, user_idea_draft=raw)


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, int(limit))].rstrip()


__all__ = [
    "KEY_REDLINE_GUIDED",
    "KEY_LAST_MOTIVE",
    "KEY_LAST_PATTERN",
    "KEY_USER_IDEA_DRAFT",
    "dialogue_projection",
    "empty_dialogue",
    "get_dialogue_memory",
    "normalize_dialogue",
    "note_user_idea_if_guided",
    "patch_dialogue_memory",
]
