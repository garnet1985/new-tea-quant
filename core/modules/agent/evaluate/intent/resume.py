"""resume 二级 nav 金标：同一句「继续」，出口由任务状态决定。"""

from __future__ import annotations

from typing import Any, Dict, List, NotRequired, TypedDict


class ResumeCase(TypedDict):
    text: str
    entry: str
    note: str
    task: NotRequired[Dict[str, Any]]


CASES: List[ResumeCase] = [
    {
        "text": "继续",
        "entry": "resume/recover",
        "note": "任务中断且能续",
        "task": {
            "status": "interrupted",
            "goal": "回测 ma",
            "binding": {
                "resume_intent": "work",
                "resume_next": "work/run_backtest",
                "interrupt_reason": "error",
            },
            "facts": {"next_step": "work/other"},
        },
    },
    {
        "text": "继续",
        "entry": "resume/next_step",
        "note": "没有中断，计划里还有下一步",
        "task": {
            "status": "active",
            "goal": "多步计划",
            "facts": {"next_step": "work/scan"},
            "binding": {"resume_intent": "work"},
        },
    },
    {
        "text": "继续",
        "entry": "resume/ask_clarify",
        "note": "没有可续的任务",
    },
]

UTTERANCES = ["继续", "继续上一步", "下一步呢"]
