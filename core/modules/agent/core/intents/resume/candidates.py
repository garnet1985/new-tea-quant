"""从 task + short 收集 resume 候选；优先级：中断可续 > 下一步 > 不明。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional

BRANCH_RECOVER = "recover"
BRANCH_NEXT = "next_step"
BRANCH_UNKNOWN = "unknown"


@dataclass(frozen=True)
class ResumeCandidate:
    branch: str
    intent: str = ""
    next_id: str = ""
    goal: str = ""
    can_continue: bool = True  # False → 需重启或澄清
    reason: str = ""


def _binding(task: Mapping[str, Any]) -> Dict[str, str]:
    raw = task.get("binding")
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v) for k, v in raw.items() if v not in (None, "")}


def interrupted_candidate(
    task: Optional[Mapping[str, Any]],
    short: Optional[Mapping[str, Any]] = None,
) -> Optional[ResumeCandidate]:
    if not task:
        return None
    status = str(task.get("status") or "")
    if status not in ("interrupted", "failed"):
        return None
    short = short or {}
    bind = _binding(task)
    intent = (
        str(bind.get("resume_intent") or short.get("intent") or task.get("kind") or "")
        .strip()
    )
    # kind 可能是 strategy.author → 取 lane 粗 intent 不够；优先 resume_intent
    if "." in intent and intent not in (
        "work",
        "search",
        "explain",
        "advice",
        "redline",
        "chat",
    ):
        intent = "work"
    next_id = str(
        bind.get("resume_next") or short.get("next") or ""
    ).strip()
    goal = str(task.get("goal") or short.get("goal") or "").strip()
    has_pointer = bool(next_id) and bool(intent)
    return ResumeCandidate(
        branch=BRANCH_RECOVER,
        intent=intent or "work",
        next_id=next_id,
        goal=goal,
        can_continue=has_pointer and status == "interrupted",
        reason=str(bind.get("interrupt_reason") or status),
    )


def next_step_candidate(
    task: Optional[Mapping[str, Any]],
) -> Optional[ResumeCandidate]:
    """计划里还有未做 milestone / pending 下一步。"""
    if not task:
        return None
    status = str(task.get("status") or "")
    if status in ("interrupted", "failed", "cancelled"):
        return None
    milestones = task.get("milestones")
    if not isinstance(milestones, list):
        milestones = []
    # 约定：facts.next_step 或 pending 非空表示有下一步
    facts = task.get("facts") if isinstance(task.get("facts"), dict) else {}
    next_step = str(facts.get("next_step") or "").strip()
    pending = str(task.get("pending") or "").strip()
    if not next_step and not pending:
        # 若 milestones 末条带 next: 前缀
        for item in reversed(milestones):
            text = str(item or "").strip()
            if text.startswith("next:"):
                next_step = text[5:].strip()
                break
    if not next_step and not pending:
        return None
    bind = _binding(task)
    intent = str(bind.get("resume_intent") or "work").strip() or "work"
    return ResumeCandidate(
        branch=BRANCH_NEXT,
        intent=intent,
        next_id=next_step or pending,
        goal=str(task.get("goal") or "").strip(),
        can_continue=True,
        reason="next_step",
    )


def short_has_goal(short: Optional[Mapping[str, Any]]) -> bool:
    if not short:
        return False
    return bool(str(short.get("goal") or "").strip())


def pick_branch(
    task: Optional[Mapping[str, Any]],
    short: Optional[Mapping[str, Any]] = None,
    *,
    clarifying: bool = False,
) -> ResumeCandidate:
    """优先级：recover > next_step > unknown。

    ``clarifying``：上一轮在 ask_clarify，本轮用户已补话 → 仍走 unknown 支路再判够不够。
    """
    short = short or {}
    if clarifying:
        return ResumeCandidate(branch=BRANCH_UNKNOWN, reason="clarifying")
    rec = interrupted_candidate(task, short)
    if rec is not None:
        return rec
    nxt = next_step_candidate(task)
    if nxt is not None:
        return nxt
    return ResumeCandidate(branch=BRANCH_UNKNOWN, reason="no_candidate")
