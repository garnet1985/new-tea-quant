"""队列按用户顺序交给执行器。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.dispatch import jobs_from_route
from core.modules.agent.core.code.nav.plan import PlanItem
from core.modules.agent.core.code.nav.router import Route


def test_plan_order_beats_legacy_queue() -> None:
    decision = Route(
        kind="worker",
        queue=("worker", "identity"),
        tone="neutral",
        plan=(
            PlanItem(i=1, action="work", text="帮我回测"),
            PlanItem(i=2, action="identity", text="你是谁"),
        ),
    )
    assert jobs_from_route(decision, "帮我回测，你是谁") == [
        ("work", "帮我回测"),
        ("identity", "你是谁"),
    ]


def test_regex_queue_uses_full_text() -> None:
    decision = Route(kind="identity", queue=("identity", "worker"))
    assert jobs_from_route(decision, "NTQ 是什么，顺便帮我回测一下") == [
        ("identity", "NTQ 是什么，顺便帮我回测一下"),
        ("work", "NTQ 是什么，顺便帮我回测一下"),
    ]


def test_explain_architecture_slice() -> None:
    decision = Route(
        kind="guide_arch",
        queue=("guide_arch",),
        plan=(PlanItem(i=1, action="explain", text="回测四步架构原理是什么"),),
    )
    assert jobs_from_route(decision, "回测四步架构原理是什么") == [
        ("explain_arch", "回测四步架构原理是什么"),
    ]
