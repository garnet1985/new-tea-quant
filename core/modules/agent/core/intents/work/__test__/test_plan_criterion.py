"""笼统提问定案：确认卡一句话结构闸 + pending 子分流弱兜底。"""

from __future__ import annotations

from core.modules.agent.core.intents.work.pending_nav import (
    INTENT_ABORT,
    INTENT_CLARIFY,
    INTENT_CONFIRM,
    INTENT_REVISE,
    classify_pending_regex,
)
from core.modules.agent.core.intents.work.reply_detect import (
    extract_plan_one_liner,
    plan_criterion_ok,
)
from core.modules.agent.core.intents.work_lanes import (
    PENDING_PLAN,
    is_pending_hold_utterance,
)


def _card(one: str) -> str:
    return (
        f"## 测试计划\n\n一句话：{one}\n\n"
        "- 样本：随机约 300 只\n\n"
        "**请回复「执行」开始。**\n"
    )


def test_reject_echo_user_question():
    user = "你可以帮我想一个有关科技股的投资策略吗？"
    assert not plan_criterion_ok(_card(user), user_text=user)


def test_reject_empty_boilerplate():
    assert not plan_criterion_ok(
        _card("按你的要求先定一个可跑默认配置"),
        user_text="想一个科技股策略",
    )


def test_reject_algorithm_question_as_line():
    q = "你这个策略算法是什么？"
    assert not plan_criterion_ok(_card(q), user_text=q)


def test_accept_concrete_rule():
    line = "科技股中收盘价站上 20 日均线且当日成交额高于近 20 日均额"
    assert plan_criterion_ok(_card(line), user_text="帮我想一个科技股策略")
    assert extract_plan_one_liner(_card(line)) == line


def test_accept_non_keyword_concrete_line():
    """结构闸：不再要求命中均线等关键词。"""
    line = "主题池内按动量排序取前 30，次日开盘买入持有 5 日"
    assert plan_criterion_ok(_card(line), user_text="帮我想一个策略")


def test_pending_hold_on_algorithm_ask():
    assert is_pending_hold_utterance("你这个策略算法是什么？")
    assert is_pending_hold_utterance("准则是什么意思")
    assert not is_pending_hold_utterance("执行")


def test_pending_nav_regex_intents():
    assert (
        classify_pending_regex("你这个策略算法是什么？", pending=PENDING_PLAN)
        == INTENT_CLARIFY
    )
    assert classify_pending_regex("执行", pending=PENDING_PLAN) == INTENT_CONFIRM
    assert (
        classify_pending_regex("换一个方案重新想", pending=PENDING_PLAN)
        == INTENT_REVISE
    )
    assert classify_pending_regex("先别跑了", pending=PENDING_PLAN) == INTENT_ABORT


def test_conservative_fallback_when_llm_classify_fails(monkeypatch):
    """有 provider 但 LLM 分类失败：歧义句追问（clarify），不再默认开干。"""
    from core.modules.agent.core.intents.work import pending_nav

    monkeypatch.setattr(pending_nav, "_classify_pending_llm", lambda *a, **k: None)
    # 无关新请求 / 较长歧义句 → clarify，禁止误当 confirm 开闸写盘
    assert (
        pending_nav.classify_pending_turn(
            "帮我看看贵州茅台最新财报", pending=PENDING_PLAN, provider_id="p1"
        )
        == INTENT_CLARIFY
    )
    # 显式确认 / 叫停口令仍可判
    assert (
        pending_nav.classify_pending_turn("执行", pending=PENDING_PLAN, provider_id="p1")
        == INTENT_CONFIRM
    )
    assert (
        pending_nav.classify_pending_turn(
            "先别跑了", pending=PENDING_PLAN, provider_id="p1"
        )
        == INTENT_ABORT
    )
    # 无 provider：保持旧默认开干语义（探针/UT 路径）
    assert (
        pending_nav.classify_pending_turn("随便，就这样", pending=PENDING_PLAN)
        == INTENT_CONFIRM
    )


def test_pending_rule_first_short_circuits_llm(monkeypatch):
    """规则先行：显式短确认 / 硬叫停走白名单不进模型；歧义句才进 LLM。"""
    from core.modules.agent.core.intents.work import pending_nav

    calls = {"n": 0}

    def fake_llm(*_a, **_k):
        calls["n"] += 1
        return "confirm"

    monkeypatch.setattr(pending_nav, "_classify_pending_llm", fake_llm)
    assert (
        pending_nav.classify_pending_turn(
            "执行", pending=PENDING_PLAN, provider_id="p1"
        )
        == INTENT_CONFIRM
    )
    assert (
        pending_nav.classify_pending_turn(
            "取消", pending=PENDING_PLAN, provider_id="p1"
        )
        == INTENT_ABORT
    )
    assert calls["n"] == 0
    # 歧义句才进 LLM 决策点
    assert (
        pending_nav.classify_pending_turn(
            "帮我看看贵州茅台最新财报", pending=PENDING_PLAN, provider_id="p1"
        )
        == INTENT_CONFIRM
    )
    assert calls["n"] == 1


def test_park_phrase_skips_the_model(tmp_path, monkeypatch):
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.intents.work.confirm import begin_plan_confirm
    from core.modules.agent.core.infra.loop.runner import run_until_output

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    begin_plan_confirm(
        "park1",
        goal="均线",
        work_entry="work/strategy_author",
        strategy_key="draft_ma",
    )
    billing: dict = {}
    out = run_until_output(
        user_text="先放下",
        session_id="park1",
        provider_id="p1",
        billing=billing,
    )
    assert "先放在旁边" in (out.output or "")
    assert int(billing.get("ask_count") or 0) == 0
    assert tm.get_task("park1") is None
    shelf = tm.get_shelf("park1")
    assert shelf[0]["binding"]["strategy_key"] == "draft_ma"
    focused = tm.restore_shelf("park1", shelf[0]["id"])
    assert focused is not None
    assert focused["id"] == shelf[0]["id"]
    view = tm.pending_frame_view("park1")
    assert view["top"]["strategy_key"] == "draft_ma"
    assert view["shelf"] == []


def test_aside_drops_the_plan_and_answers_the_new_question(tmp_path, monkeypatch):
    """换话题不再钉回计划卡。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.intents.work.confirm import begin_plan_confirm
    from core.modules.agent.core.nav.plan import PlanItem, TurnPlan
    from core.modules.agent.core.nav.router import route

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    begin_plan_confirm(
        "aside1",
        goal="均线",
        work_entry="work/strategy_author",
        strategy_key="draft_ma",
    )
    import core.modules.agent.core.intents.work.pending_nav as pending_nav
    import core.modules.agent.core.nav.router as router_mod

    monkeypatch.setattr(pending_nav, "_classify_pending_llm", lambda *_a, **_k: "aside")

    def fake_classify(raw, **_k):
        return TurnPlan(
            tone="neutral",
            items=(PlanItem(i=1, action="explain", text=raw),),
        )

    monkeypatch.setattr(router_mod, "classify_route", fake_classify)
    out = route(
        "夏普比率是什么",
        provider_id="p1",
        session_id="aside1",
    )
    assert out.kind == "explain"
    assert tm.get_task("aside1") is None
    shelf = tm.get_shelf("aside1")
    assert len(shelf) == 1
    assert shelf[0]["binding"]["strategy_key"] == "draft_ma"
    assert shelf[0]["pending"]
    restored = route("继续", provider_id="p1", session_id="aside1")
    assert restored.kind == "work"
    assert "shelf_restore" in restored.flags
    back = tm.get_task("aside1")
    assert back is not None
    assert back["binding"]["strategy_key"] == "draft_ma"


def test_aside_routed_back_into_work_does_not_open_a_plan(tmp_path, monkeypatch):
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.intents.work.chains.entry import WorkStrategyAuthorChain

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    question = "当前默认的交易规则是什么？"
    ctx = StepContext(
        user_text=question,
        session_id="aside2",
        billing={"_aside": question},
    )
    out = WorkStrategyAuthorChain().run(ctx)
    assert out.handoff_intent == "explain"
    assert "策略计划" not in (out.output or "")


def test_clarify_does_not_repeat_the_plan(tmp_path, monkeypatch):
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.intents.work.confirm import begin_plan_confirm
    from core.modules.agent.core.intents.work.run import run

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    begin_plan_confirm(
        "clarify1",
        goal="均线",
        work_entry="work/strategy_author",
        strategy_key="draft_ma",
    )
    import core.modules.agent.core.intents.work.pending_nav as pending_nav

    monkeypatch.setattr(pending_nav, "_classify_pending_llm", lambda *_a, **_k: "clarify")
    out = run("止损是什么意思", session_id="clarify1", provider_id="p1")
    assert out.handoff_intent == "explain"
    assert "策略计划" not in (out.output or "")


def test_pending_hard_abort_yields_to_revise(monkeypatch):
    """「先别跑 + 改准则」是 revise 意图，硬叫停白名单不误杀（交 LLM/兜底）。"""
    from core.modules.agent.core.intents.work import pending_nav

    monkeypatch.setattr(
        pending_nav, "_classify_pending_llm", lambda *a, **k: "revise"
    )
    assert (
        pending_nav.classify_pending_turn(
            "先别跑，我想改一下准则", pending=PENDING_PLAN, provider_id="p1"
        )
        == INTENT_REVISE
    )
