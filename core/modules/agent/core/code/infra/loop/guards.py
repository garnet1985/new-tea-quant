"""call / handoff 防环：同 bubble 硬顶。见 CONCEPTS、DEC-14。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from core.modules.agent.core.code.infra.loop.types import (
    CALL_STACK_MAX,
    HANDOFF_HOPS_MAX,
    StepResult,
)


def _stack(short: Mapping[str, Any]) -> List[Dict[str, Any]]:
    raw = short.get("call_stack")
    return list(raw) if isinstance(raw, list) else []


def _hops(short: Mapping[str, Any]) -> int:
    try:
        return int(short.get("handoff_hops") or 0)
    except (TypeError, ValueError):
        return 0


def _visited_intents(short: Mapping[str, Any]) -> List[str]:
    raw = short.get("intent_visited")
    if isinstance(raw, list):
        return [str(x) for x in raw]
    cur = short.get("intent")
    return [str(cur)] if cur else []


def validate_transition(
    result: StepResult,
    *,
    short: Mapping[str, Any],
    current_intent: str,
) -> Tuple[bool, str]:
    """校验一步结果是否允许；失败时 loop 应 give_up / 固定收束，不得静默重试。"""
    st = result.status
    if st == "call":
        if not result.call_intent:
            return False, "call 缺少 call_intent"
        if not result.return_to:
            return False, "call 缺少 return_to（接回点）"
        if result.call_intent == current_intent:
            return False, "禁止 call 自身 intent"
        depth = len(_stack(short))
        if depth >= CALL_STACK_MAX:
            return False, f"call 栈已满（max={CALL_STACK_MAX}）；禁止 call 套 call"
        return True, ""

    if st == "handoff":
        if not result.handoff_intent:
            return False, "handoff 缺少 handoff_intent"
        if result.handoff_intent == current_intent:
            return False, "禁止 handoff 到当前 intent"
        if _hops(short) >= HANDOFF_HOPS_MAX:
            return False, f"handoff 次数已满（max={HANDOFF_HOPS_MAX}）"
        visited = _visited_intents(short)
        if result.handoff_intent in visited:
            return False, "禁止 handoff 回到已访问 intent（防 A→B→A）"
        if _stack(short):
            return False, "call 栈未清时禁止 handoff；先接回或放弃 borrow"
        return True, ""

    return True, ""


def patch_after_transition(
    result: StepResult,
    *,
    short: Mapping[str, Any],
    current_intent: str,
) -> Dict[str, Any]:
    """生成 short_patch 增量（与 result.short_patch 合并前调用）。"""
    patch: Dict[str, Any] = {}
    if result.status == "call":
        stack = _stack(short)
        stack.append(
            {
                "from": current_intent,
                "to": result.call_intent,
                "return_to": result.return_to,
            }
        )
        patch["call_stack"] = stack
        patch["intent"] = result.call_intent
    elif result.status == "handoff":
        visited = _visited_intents(short)
        if current_intent and current_intent not in visited:
            visited.append(current_intent)
        if result.handoff_intent and result.handoff_intent not in visited:
            visited.append(result.handoff_intent)
        patch["intent_visited"] = visited
        patch["handoff_hops"] = _hops(short) + 1
        patch["intent"] = result.handoff_intent
        patch["misroute_from"] = current_intent
    return patch
