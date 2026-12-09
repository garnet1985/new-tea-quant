"""对话态记忆（M0）：会话内旗标与短草稿，投影给 Navigator / context。

Global / Task / Recent 见 PROVIDER_AND_NAVIGATOR Context；本期只落对话态。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.policy.conf import (
    DEFAULT_SESSION_ID,
    DIALOGUE_IDEA_MAX_CHARS,
    DIALOGUE_MOTIVES,
    DIALOGUE_PATTERN_MAX_CHARS,
)

# state.json["dialogue"] 字段名（SSOT）
KEY_REDLINE_TYPES = "redline_types"
KEY_LAST_MOTIVE = "last_motive"
KEY_USER_IDEA_DRAFT = "user_idea_draft"
KEY_LAST_PATTERN = "last_pattern"
# redline 二级：有意识 A 计数（遇 B 清零；见 intents/redline）
KEY_REDLINE_A_COUNT = "redline_a_count"
KEY_REDLINE_LAST_BRANCH = "redline_last_branch"


def empty_dialogue() -> Dict[str, Any]:
    return {
        KEY_REDLINE_TYPES: [],
        KEY_LAST_MOTIVE: "",
        KEY_USER_IDEA_DRAFT: "",
        KEY_LAST_PATTERN: "",
        KEY_REDLINE_A_COUNT: 0,
        KEY_REDLINE_LAST_BRANCH: "",
    }


def normalize_dialogue(raw: Any) -> Dict[str, Any]:
    """任意输入 → 规范对话态字典。"""
    base = empty_dialogue()
    if not isinstance(raw, dict):
        return base
    base[KEY_REDLINE_TYPES] = _redline_types(raw.get(KEY_REDLINE_TYPES))
    motive = str(raw.get(KEY_LAST_MOTIVE) or "").strip()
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
    try:
        base[KEY_REDLINE_A_COUNT] = max(0, int(raw.get(KEY_REDLINE_A_COUNT) or 0))
    except (TypeError, ValueError):
        base[KEY_REDLINE_A_COUNT] = 0
    branch = str(raw.get(KEY_REDLINE_LAST_BRANCH) or "").strip().upper()
    base[KEY_REDLINE_LAST_BRANCH] = branch if branch in {"A", "B"} else ""
    return base


def get_dialogue_memory(session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    from core.modules.agent.core.code.infra.memory.session_store import load_state

    state = load_state(session_id)
    return normalize_dialogue(state.get("dialogue"))


def patch_dialogue_memory(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    redline_type: Optional[str] = None,
    last_motive: Optional[str] = None,
    user_idea_draft: Optional[str] = None,
    last_pattern: Optional[str] = None,
) -> Dict[str, Any]:
    """部分更新对话态；未传字段保持原值。返回规范后的对话态。"""
    from core.modules.agent.core.code.infra.memory.session_store import load_state, save_state

    state = load_state(session_id)
    current = normalize_dialogue(state.get("dialogue"))
    if redline_type is not None:
        kind = str(redline_type or "").strip()
        if kind in DIALOGUE_MOTIVES and kind not in current[KEY_REDLINE_TYPES]:
            current[KEY_REDLINE_TYPES] = [*current[KEY_REDLINE_TYPES], kind]
    if last_motive is not None:
        motive = str(last_motive or "").strip()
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
    guided = d.get(KEY_REDLINE_TYPES) or []
    if guided:
        labels = _type_labels(guided)
        lines.append("已对以下红线做过一次引导：" + "、".join(labels))
        lines.append("同一类再问或拒绝引导则直接拒绝")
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
    from core.modules.agent.core.code.intents.redline.classify import is_insist
    from core.modules.agent.core.code.nav import patterns as P

    raw = str(text or "").strip()
    if not raw:
        return None
    mem = get_dialogue_memory(session_id)
    if not (mem.get(KEY_REDLINE_TYPES) or []) and not int(
        mem.get(KEY_REDLINE_A_COUNT) or 0
    ):
        return None
    if (
        P.is_investment_advice_trap(raw)
        or P.is_profit_guarantee(raw)
        or is_insist(raw)
    ):
        return None
    # 合法动机：清 A 计数（开闸）
    from core.modules.agent.core.code.intents.redline.state import clear_a_count

    clear_a_count(session_id)
    return patch_dialogue_memory(session_id, user_idea_draft=raw)


def _redline_types(raw: Any) -> list:
    if not isinstance(raw, list):
        return []
    found: list = []
    for item in raw:
        key = str(item or "").strip()
        if key in DIALOGUE_MOTIVES and key not in found:
            found.append(key)
    return found


def _type_labels(types: list) -> list:
    labels = {
        "pick": "要交易名单",
        "decision": "代做买卖决策",
        "guarantee": "寻求收益保证",
        "story": "按现象要标的",
        "novice": "还不了解产品边界",
    }
    return [str(labels.get(key) or key) for key in types]


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, int(limit))].rstrip()


__all__ = [
    "KEY_REDLINE_TYPES",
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
