"""resume short 视图：复用被中断 intent 的 short，不另开一套。"""

from __future__ import annotations

from typing import Any, Dict


def empty_state(goal: str = "") -> Dict[str, Any]:
    return {
        "intent": "resume",
        "goal": goal,
        "path": [],
        "next": None,
        "status": "active",
        "resume_clarifying": False,
        "resume_clarify_count": 0,
    }
