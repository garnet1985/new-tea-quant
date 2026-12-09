"""intent=work 的 short memory schema。"""

from __future__ import annotations

from typing import Any, Dict, List


def empty_state(goal: str = "", *, branch: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "intent": "work",
        "goal": goal,
        "path": [],
        "next": None,
        "status": "active",
        "work_branch": branch or None,
        "work_sub": None,
        "work_entry": None,
        "blocked_confirm": False,
        "return_to": None,
    }
    return out


def mark_visited(state: Dict[str, Any], chain_id: str, *, outcome: str) -> Dict[str, Any]:
    path: List[Dict[str, str]] = list(state.get("path") or [])
    path.append({"chain": chain_id, "outcome": outcome})
    state = dict(state)
    state["path"] = path
    return state
