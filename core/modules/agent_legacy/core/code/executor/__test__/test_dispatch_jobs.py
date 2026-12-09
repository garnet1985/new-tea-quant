"""队列按用户顺序交给执行器。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.dispatch import jobs_from_route
from core.modules.agent_legacy.core.code.nav.plan import PlanItem
from core.modules.agent_legacy.core.code.nav.router import Route, regex_route


def test_plan_order() -> None:
    decision = Route(
        kind="work",
        queue=("work", "identity"),
        tone="neutral",
        plan=(
            PlanItem(i=1, action="work", text="帮我回测"),
            PlanItem(i=2, action="identity", text="你是谁"),
        ),
    )
    assert jobs_from_route(decision, "帮我回测，你是谁") == [
        ("work", "帮我回测", False),
        ("identity", "你是谁", False),
    ]


def test_without_plan_is_empty() -> None:
    decision = Route(kind="identity", queue=("identity", "work"))
    assert jobs_from_route(decision, "NTQ 是什么，顺便帮我回测一下") == []


def test_regex_route_carries_plan() -> None:
    decision = regex_route("NTQ 是什么，顺便帮我回测一下")
    assert jobs_from_route(decision, "NTQ 是什么，顺便帮我回测一下") == [
        ("identity", "NTQ 是什么，顺便帮我回测一下", False),
        ("work", "NTQ 是什么，顺便帮我回测一下", False),
    ]


def test_explain_architecture_slice() -> None:
    decision = Route(
        kind="explain",
        queue=("explain",),
        plan=(PlanItem(i=1, action="explain", text="回测四步架构原理是什么"),),
    )
    assert jobs_from_route(decision, "回测四步架构原理是什么") == [
        ("explain_arch", "回测四步架构原理是什么", False),
    ]

