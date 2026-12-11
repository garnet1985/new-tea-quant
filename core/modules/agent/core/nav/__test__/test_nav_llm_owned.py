"""LLM 全权语义分流后的 nav 契约测试。

- 模型结果原样生效（正则不得 override）
- 红线安全网只加不减
- LLM 失败重试一次；仍失败降级正则且 degraded 可见
- 状态契约（纯续跑）在 LLM 之前短路，零模型调用
"""

from __future__ import annotations

from typing import Optional

from core.modules.agent.core.nav import router as router_mod
from core.modules.agent.core.nav.plan import PlanItem, TurnPlan
from core.modules.agent.core.nav.router import Route, route


def _plan(*actions: str) -> TurnPlan:
    return TurnPlan(
        tone="neutral",
        items=tuple(
            PlanItem(i=i, action=a, text="", continues=False)
            for i, a in enumerate(actions, start=1)
        ),
    )


def _route_with(
    monkeypatch,
    text: str,
    plan_or_none,
    *,
    provider_id: str = "test-provider",
) -> tuple[Route, dict]:
    calls = {"n": 0}

    def fake_classify(raw, *, provider_id="x", billing=None, memory_block=""):
        calls["n"] += 1
        return plan_or_none

    monkeypatch.setattr(router_mod, "classify_route", fake_classify)
    billing: dict = {}
    decision = route(
        text, provider_id=provider_id, billing=billing, session_id=None
    )
    return decision, {"calls": calls["n"], "billing": billing}


def test_model_result_not_overridden(monkeypatch):
    """模型判 advice，不得被任何正则 overlay 改写（I22 回归）。"""
    decision, meta = _route_with(
        monkeypatch, "我自己有个想法，想验证一下", _plan("advice")
    )
    assert decision.kind == "advice"
    assert "go_now_overlay" not in (decision.flags or ())
    assert meta["calls"] == 1


def test_redline_safety_net_only_tightens(monkeypatch):
    """收益保证漏拦 → 补拦 redline；模型已判 redline 则原样。"""
    decision, _ = _route_with(monkeypatch, "保证能赚钱吗", _plan("explain"))
    assert decision.kind == "redline"
    assert "redline_safety_net" in decision.flags

    kept, _ = _route_with(monkeypatch, "保证能赚钱吗", _plan("redline"))
    assert kept.kind == "redline"

    # 非收益保证的语义句不受安全网影响
    plain, _ = _route_with(
        monkeypatch, "这个策略能赚钱吗", _plan("explain")
    )
    assert plain.kind == "explain"


def test_llm_retry_once_then_success(monkeypatch):
    """第一次失败重试一次；成功则走 model，不再降级。"""
    state = {"n": 0}

    def flaky(raw, *, provider_id="x", billing=None, memory_block=""):
        state["n"] += 1
        if state["n"] == 1:
            return None
        return _plan("work")

    monkeypatch.setattr(router_mod, "classify_route", flaky)
    billing: dict = {}
    decision = route(
        "帮我改止损并重跑回测",
        provider_id="test-provider",
        billing=billing,
        session_id=None,
    )
    assert state["n"] == 2
    assert decision.kind == "work"
    assert billing["_route"]["source"] == "model"


def test_llm_failure_degrades_visibly(monkeypatch):
    """两次都失败 → 正则降级，billing 记 degraded（换脑可统计）。"""
    monkeypatch.setattr(
        router_mod, "classify_route", lambda *a, **k: None
    )
    billing: dict = {}
    decision = route(
        "帮我改止损并重跑回测",
        provider_id="test-provider",
        billing=billing,
        session_id=None,
    )
    assert decision.kind == "work"
    assert billing["_route"]["source"] == "regex"
    assert billing["_route"].get("degraded") is True


def test_resume_contract_short_circuits_llm(monkeypatch):
    """纯「继续」零模型调用，契约直出 resume。"""
    decision, meta = _route_with(monkeypatch, "继续", _plan("explain"))
    assert decision.kind == "resume"
    assert "resume_contract" in decision.flags
    assert meta["calls"] == 0
    assert meta["billing"]["_route"]["source"] == "contract"


def test_confirm_mislabeled_falls_to_unknown():
    """模型漏禁令输出 confirm：不再正则猜意图，parse 层落 unknown 诚实收束。"""
    from core.modules.agent.core.nav.coerce import coerce_plan_action
    from core.modules.agent.core.nav.plan import parse_turn_plan

    assert coerce_plan_action("confirm") == "unknown"
    plan = parse_turn_plan(
        '{"tone":"neutral","items":[{"i":1,"action":"confirm","text":"执行"}]}'
    )
    assert plan is not None
    assert plan.items[0].action == "unknown"


def test_multi_question_queue_deduped(monkeypatch):
    """同 action 多问只入队一次（explain×2 → explain）。"""
    decision, _ = _route_with(
        monkeypatch,
        "夏普是什么，索提诺又是什么",
        _plan("explain", "explain"),
    )
    assert decision.queue == ("explain",)


def test_redline_safety_net_keeps_rest_of_pipeline():
    """安全网不吞 pipeline：多问里有收益保证 → redline 独占收束。"""
    out = router_mod._redline_safety_net(
        Route(kind="work", queue=("work", "explain")), "顺便问问能不能保证赚钱"
    )
    assert out.kind == "redline"
    assert "redline_safety_net" in out.flags

def test_regex_fallback_non_cjk_is_unknown():
    """降级路径守卫：非中文且词面零命中 → unknown，不硬套 explain（I33/I34 教训）。"""
    from core.modules.agent.core.nav.router import regex_route

    assert regex_route("asdkjfhqwe").kind == "unknown"
    assert regex_route("book me a flight to Shanghai").kind == "unknown"
    # 中文口语失配仍落 explain（降级路径对中文有基本价值）
    assert regex_route("这个参数咋配来着").kind == "explain"
