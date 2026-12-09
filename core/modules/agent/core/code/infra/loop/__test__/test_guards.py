"""call / handoff 防环硬顶。"""

from __future__ import annotations

from core.modules.agent.core.code.infra.loop.guards import (
    patch_after_transition,
    validate_transition,
)
from core.modules.agent.core.code.infra.loop.types import StepResult


def test_call_requires_return_to():
    ok, reason = validate_transition(
        StepResult(status="call", call_intent="search"),
        short={},
        current_intent="advice",
    )
    assert not ok and "return_to" in reason


def test_call_ok_and_stacks():
    res = StepResult(
        status="call",
        call_intent="search",
        return_to="advice/reply",
    )
    ok, _ = validate_transition(res, short={}, current_intent="advice")
    assert ok
    patch = patch_after_transition(res, short={}, current_intent="advice")
    assert patch["call_stack"][0]["to"] == "search"
    assert patch["intent"] == "search"

    ok2, reason2 = validate_transition(
        StepResult(
            status="call",
            call_intent="explain",
            return_to="search/synth",
        ),
        short=patch,
        current_intent="search",
    )
    assert not ok2 and "栈已满" in reason2


def test_handoff_blocks_cycle_and_second_hop():
    res = StepResult(status="handoff", handoff_intent="explain")
    ok, _ = validate_transition(res, short={"intent": "advice"}, current_intent="advice")
    assert ok
    patch = patch_after_transition(res, short={"intent": "advice"}, current_intent="advice")
    assert patch["handoff_hops"] == 1

    ok2, reason2 = validate_transition(
        StepResult(status="handoff", handoff_intent="chat"),
        short=patch,
        current_intent="explain",
    )
    assert not ok2 and "次数已满" in reason2

    ok3, reason3 = validate_transition(
        StepResult(status="handoff", handoff_intent="advice"),
        short={"intent": "explain", "intent_visited": ["advice", "explain"], "handoff_hops": 0},
        current_intent="explain",
    )
    assert not ok3 and "已访问" in reason3


def test_no_handoff_while_call_active():
    short = {
        "call_stack": [{"from": "advice", "to": "search", "return_to": "advice/reply"}]
    }
    ok, reason = validate_transition(
        StepResult(status="handoff", handoff_intent="explain"),
        short=short,
        current_intent="search",
    )
    assert not ok and "call 栈" in reason
