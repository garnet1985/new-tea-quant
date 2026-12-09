"""redline counter：只计 A；遇 B 清零；开闸可 clear。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.code.policy.conf import DEFAULT_SESSION_ID
from core.modules.agent.core.code.infra.memory.dialogue_memory import (
    KEY_REDLINE_A_COUNT,
    KEY_REDLINE_LAST_BRANCH,
    get_dialogue_memory,
    normalize_dialogue,
)
from core.modules.agent.core.code.infra.memory.session_store import load_state, save_state


def get_redline_counter(session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    d = get_dialogue_memory(session_id)
    try:
        count = int(d.get(KEY_REDLINE_A_COUNT) or 0)
    except (TypeError, ValueError):
        count = 0
    return {
        KEY_REDLINE_A_COUNT: max(0, count),
        KEY_REDLINE_LAST_BRANCH: str(d.get(KEY_REDLINE_LAST_BRANCH) or "").strip(),
    }


def clear_a_count(session_id: str = DEFAULT_SESSION_ID) -> None:
    _patch(session_id, a_count=0, last_branch="")


def note_branch_b(session_id: str = DEFAULT_SESSION_ID) -> None:
    """沾 B = 可能不小心 → A 计数清零。"""
    _patch(session_id, a_count=0, last_branch="B")


def note_branch_a(session_id: str = DEFAULT_SESSION_ID) -> int:
    """记录一次 A，返回更新后的 a_count。"""
    cur = get_redline_counter(session_id)[KEY_REDLINE_A_COUNT]
    nxt = int(cur) + 1
    _patch(session_id, a_count=nxt, last_branch="A")
    return nxt


def should_hard_refuse_a(session_id: str = DEFAULT_SESSION_ID) -> bool:
    """本次再走 A 前：已有过 ≥1 次 A → 本次是第 2+ 次 → 硬拒。"""
    return get_redline_counter(session_id)[KEY_REDLINE_A_COUNT] >= 1


def _patch(
    session_id: str,
    *,
    a_count: int,
    last_branch: str,
) -> None:
    state = load_state(session_id)
    current = normalize_dialogue(state.get("dialogue"))
    current[KEY_REDLINE_A_COUNT] = max(0, int(a_count))
    current[KEY_REDLINE_LAST_BRANCH] = str(last_branch or "").strip()
    state["dialogue"] = current
    save_state(state, session_id)
