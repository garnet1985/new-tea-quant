"""intent=explain 的 short memory schema（骨架）。"""

from __future__ import annotations

from typing import Any, Dict, List


def empty_state(goal: str = "") -> Dict[str, Any]:
    return {
        "intent": "explain",
        "goal": goal,
        "path": [],
        "next": None,
        "status": "active",
    }


def mark_visited(state: Dict[str, Any], chain_id: str, *, outcome: str) -> Dict[str, Any]:
    path: List[Dict[str, str]] = list(state.get("path") or [])
    path.append({"chain": chain_id, "outcome": outcome})
    state = dict(state)
    state["path"] = path
    return state
