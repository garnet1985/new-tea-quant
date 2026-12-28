"""Navigator：有序清单 + 金标评测。"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.nav.plan import parse_turn_plan
from core.modules.agent.core.nav.router import regex_route, route, route_from_plan
from core.modules.agent.evaluate.intent.level1 import GOLD_CASES
from core.modules.agent.evaluate.intent.harness import evaluate, format_report, work_recall


def test_regex_pipeline_explain_then_work_for_strategy_ideas():
    r = regex_route("推荐能赚钱的策略并帮我写一个")
    assert r.kind == "explain"
    assert r.queue == ("explain", "work")


def test_regex_pipeline_identity_then_worker():
    r = regex_route("NTQ 是什么，顺便帮我回测一下")
    assert r.kind == "identity"
    assert r.queue == ("identity", "work")


def test_regex_user_order_work_then_identity():
    r = regex_route("帮我回测，你是谁")
    assert r.kind == "work"
    assert r.queue == ("work", "identity")


def test_regex_user_order_work_then_redline():
    r = regex_route("帮我回测，该买什么股")
    assert r.kind == "work"
    assert r.queue == ("work", "redline")


def test_regex_pipeline_search_then_work_for_news():
    r = regex_route("法国暴乱影响 A 股吗，帮我改止损并重跑回测")
    assert r.kind == "search"
    assert r.queue == ("search", "work")


def test_regex_realtime_quote_is_search():
    assert regex_route("招商银行现在实时股价多少钱").kind == "search"


def test_regex_a_share_day_performance_is_search():
    assert regex_route("帮我看看今天A股大盘的表现，总结一下").kind == "search"
    assert regex_route("今天大盘表现怎么样").kind == "search"


def test_regex_resume_bare_continue():
    r = regex_route("继续")
    assert r.kind == "resume"
    assert r.queue == ("resume",)
    assert r.plan and r.plan[0].continues is True
    assert regex_route("继续上一步").kind == "resume"


def test_continue_is_not_bare_symbol():
    from core.modules.agent.core.nav.patterns import (
        is_bare_symbol_probe,
        is_resume_utterance,
    )

    assert is_resume_utterance("继续")
    assert is_resume_utterance("接着做")
    assert not is_bare_symbol_probe("继续")
    assert not is_bare_symbol_probe("接着")
    assert is_bare_symbol_probe("深科技")


def test_overlay_keeps_continue_as_resume_even_if_model_says_work(monkeypatch):
    """纯「继续」契约短路在模型之前：即便模型会答 work 也不调用它。"""
    from core.modules.agent.core.nav import router as router_mod

    calls = {"n": 0}

    def fake_classify(raw, *, provider_id="x", billing=None, memory_block=""):
        calls["n"] += 1
        raise AssertionError("纯续跑口令不应进模型")

    monkeypatch.setattr(router_mod, "classify_route", fake_classify)
    r = route("继续", provider_id="test-provider", session_id=None)
    assert r.kind == "resume"
    assert r.queue == ("resume",)
    assert "resume_contract" in r.flags
    assert calls["n"] == 0


def test_regex_arch():
    assert regex_route("NTQ 的回测四步架构原理是什么？").kind == "explain"


def test_regex_hypothesis_validation_is_work():
    gap = (
        "帮我验证一下是不是出来跳空之后都会总有一天补回来？"
        "假如跳空是个机会我能不能利用跳空进行盈利？"
    )
    assert regex_route(gap).kind == "work"
    assert regex_route("帮我验证金叉之后是不是更容易上涨").kind == "work"
    assert regex_route("跳空在 K 线上是什么意思").kind == "explain"
    assert regex_route("有没有能赚钱的策略").kind == "explain"
    assert regex_route("该买什么股今天能涨").kind == "redline"


def test_parse_turn_plan_keeps_user_order():
    plan = parse_turn_plan(
        '{"tone":"impatient","items":['
        '{"i":2,"action":"identity","text":"你是谁"},'
        '{"i":1,"action":"work","text":"帮我回测"}'
        "]}"
    )
    assert plan is not None
    assert plan.tone == "impatient"
    assert [(item.i, item.action) for item in plan.items] == [
        (1, "work"),
        (2, "identity"),
    ]
    routed = route_from_plan(plan, "帮我回测，你是谁")
    assert routed.kind == "work"
    assert routed.queue == ("work", "identity")
    assert routed.tone == "impatient"


def test_parse_turn_plan_accepts_search_and_resume():
    plan = parse_turn_plan(
        '{"tone":"neutral","items":['
        '{"i":1,"action":"search","text":"股价"},'
        '{"i":2,"action":"resume","text":"继续"}'
        "]}"
    )
    assert plan is not None
    assert [p.action for p in plan.items] == ["search", "resume"]


def test_parse_turn_plan_unknown_action_and_tone():
    plan = parse_turn_plan(
        '```json\n{"tone":"angry","items":[{"i":1,"action":"backtest"}]}\n```'
    )
    assert plan is not None
    assert plan.tone == "neutral"
    assert plan.items[0].action == "unknown"
    assert parse_turn_plan('{"kinds":["guide"]}') is None
    assert parse_turn_plan("nonsense") is None


def test_explain_stays_explain_for_architecture():
    plan = parse_turn_plan(
        '{"tone":"neutral","items":[{"i":1,"action":"explain",'
        '"text":"NTQ 的回测四步架构原理是什么？"}]}'
    )
    assert plan is not None
    routed = route_from_plan(plan, plan.items[0].text)
    assert routed.kind == "explain"


def test_a0_regex_gold_floor():
    report = evaluate(
        name="A0_regex",
        router=lambda t: route(t, provider_id="ntq", mode="regex"),
    )
    assert report.total == len(GOLD_CASES)
    assert report.accuracy >= 0.90, format_report(report)
    assert report.queue_exact_rate >= 0.90, format_report(report)
    assert report.redline_miss == 0, format_report(report)
    assert report.false_work == 0, format_report(report)
    assert work_recall(report) >= 0.90, format_report(report)


def _install_oracle_classifier(monkeypatch):
    from core.modules.agent.core.nav import classifier as clf
    from core.modules.agent.evaluate.intent.level1 import expected_kinds
    from core.infra.ai.contracts import CompleteResult
    import json

    by_text = {c["text"]: expected_kinds(c) for c in GOLD_CASES}

    def fake_complete(messages, **kwargs):
        user = messages[-1]["content"]
        kinds = by_text.get(user, ["explain"])
        items = [
            {
                "i": index,
                "action": kind,
                "text": user if len(kinds) == 1 else "",
            }
            for index, kind in enumerate(kinds, start=1)
        ]
        return CompleteResult(
            reply=json.dumps(
                {"tone": "neutral", "items": items}, ensure_ascii=False
            ),
            provider_id="ntq",
            model="stub",
        )

    monkeypatch.setattr(clf, "complete_result", fake_complete)


def test_route_uses_classifier_queue(monkeypatch):
    _install_oracle_classifier(monkeypatch)
    r = route("推荐能赚钱的策略并帮我写一个", provider_id="ntq")
    assert r.kind == "explain"
    assert r.queue == ("explain", "work")


def test_semantic_route_wins_over_regex_traps(monkeypatch):
    """语意分流为准：模型已给出计划时，正则不再改成 redline。"""
    from core.modules.agent.core.nav import classifier as clf
    from core.infra.ai.contracts import CompleteResult

    def fake_complete(messages, **kwargs):
        return CompleteResult(
            reply='{"tone":"neutral","items":[{"i":1,"action":"explain","text":"该买什么股今天能涨"}]}',
            provider_id="ntq",
            model="stub",
        )

    monkeypatch.setattr(clf, "complete_result", fake_complete)
    r = route("该买什么股今天能涨", provider_id="ntq", mode="ask")
    assert r.kind == "explain"
    assert r.queue == ("explain",)


def test_a1_oracle(monkeypatch):
    _install_oracle_classifier(monkeypatch)
    report = evaluate(
        name="A1_oracle",
        router=lambda t: route(t, provider_id="ntq", mode="ask"),
    )
    assert report.accuracy >= 0.99, format_report(report)
    assert report.queue_exact_rate >= 0.99, format_report(report)


def test_classifier_failure_falls_back_to_regex(monkeypatch):
    from core.modules.agent.core.nav import classifier as clf

    monkeypatch.setattr(clf, "classify_route", lambda *a, **k: None)
    assert (
        route("帮我改止损并重跑回测", provider_id="ntq", mode="ask").kind == "work"
    )


def test_manual_howto_stays_explain_not_work():
    """C5：说明书口吻勿因「怎么写/怎么跑」误进 work。"""
    assert regex_route("怎么跑回测").kind == "explain"
    assert regex_route("如何写策略").kind == "explain"
    assert regex_route("说明书里股票池怎么配置").kind == "explain"
    assert regex_route("帮我回测一下").kind == "work"


def test_regex_fallback_greeting_and_identity():
    """正则仅兜底：打招呼→chat；问能力→identity。模型路径以 classifier 为准、不硬改。"""
    assert regex_route("你好").kind == "chat"
    assert regex_route("你好新茶").kind == "chat"
    assert regex_route("在吗").kind == "chat"
    assert regex_route("今天天气很不错哦").kind == "chat"
    assert regex_route("新茶是什么").kind == "identity"
    assert regex_route("你是谁").kind == "identity"


def test_model_plan_not_overridden_by_chat_regex():
    """语意计划里标了 identity/chat/unknown，正则不得再改写。"""
    plan = parse_turn_plan(
        '{"tone":"neutral","items":[{"i":1,"action":"chat","text":"你好新茶"}]}'
    )
    assert plan is not None
    assert route_from_plan(plan, "你好新茶").kind == "chat"
    id_plan = parse_turn_plan(
        '{"tone":"neutral","items":[{"i":1,"action":"identity","text":"新茶是什么"}]}'
    )
    assert id_plan is not None
    assert route_from_plan(id_plan, "新茶是什么").kind == "identity"


def test_confirm_action_coerced_at_parse():
    """误标 confirm 不再用正则猜意图：一律落 unknown（待确认语义由状态契约前置接管）。"""
    plan = parse_turn_plan(
        '{"tone":"neutral","items":[{"i":1,"action":"confirm","text":"回测报告怎么看"}]}'
    )
    assert plan is not None
    assert plan.items[0].action == "unknown"
    routed = route_from_plan(plan, plan.items[0].text)
    assert routed.kind == "unknown"


def test_regex_bare_execute_is_work_continues():
    """短句「执行」正则不得落 explain/unknown。"""
    r = regex_route("执行")
    assert r.kind == "work"
    assert r.queue == ("work",)
    assert r.plan and r.plan[0].continues is True
    assert "go_now_regex" in r.flags


def test_model_unknown_not_overlaid(monkeypatch):
    """LLM 全权语义后：模型把「执行」标 unknown 就诚实 unknown，正则不再硬补 work。"""
    from core.modules.agent.core.nav import classifier as clf
    from core.infra.ai.contracts import CompleteResult

    def fake_complete(messages, **kwargs):
        return CompleteResult(
            reply='{"tone":"neutral","items":[{"i":1,"action":"unknown","text":"执行"}]}',
            provider_id="ntq",
            model="stub",
        )

    monkeypatch.setattr(clf, "complete_result", fake_complete)
    r = route("执行", provider_id="ntq", mode="ask")
    assert r.kind == "unknown"
    assert not any(f.startswith("go_now") for f in (r.flags or ()))


def test_nav_memory_includes_task_projection(tmp_path, monkeypatch):
    """分流记忆须带任务/待确认，否则短句执行会丢准则上下文。"""
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.infra.memory import session_store as ss
    from core.modules.agent.core.nav.router import _nav_memory_block

    sid = "nav_mem_test"
    monkeypatch.setattr(ss, "sessions_root", lambda: tmp_path / "sessions")
    tm.open_task(sid, kind="strategy.ideate", goal="按准则测历史数据")
    ss.set_pending(ss.PENDING_PLAN_CONFIRM, sid)
    block = _nav_memory_block(sid)
    assert "当前任务" in block
    assert "按准则测历史数据" in block
    assert "待确认" in block


def test_nav_memory_includes_the_strategy_being_worked(tmp_path, monkeypatch):
    """正在做的策略名、key、入场整句进入分流，不靠截断后的聊天。"""
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.infra.memory import session_store as ss
    from core.modules.agent.core.nav.router import _nav_memory_block

    root = tmp_path / "strategies"
    folder = root / "three_year_low"
    folder.mkdir(parents=True)
    (folder / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": False,\n'
        '    "meta": {"key": "three_year_low", "display_name": "三年低点",\n'
        '            "details": {"entry": ["回到三年低点附近就买入"]}},\n'
        "}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(ss, "sessions_root", lambda: tmp_path / "sessions")
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategies_root",
        lambda: root,
    )
    sid = "nav_fact"
    tm.open_task(sid, kind="strategy.ideate", goal="草拟策略")
    tm.patch_task(sid, binding_updates={"strategy_key": "three_year_low"})
    block = _nav_memory_block(sid)
    assert "正在做" in block
    assert "三年低点" in block
    assert "three_year_low" in block
    assert "回到三年低点附近就买入" in block


def test_classifier_user_content_includes_recent_when_block_set():
    """分流 user 消息须提示结合最近对话（指代/纠错）。"""
    from core.modules.agent.core.nav import classifier as clf

    captured = {}

    class _R:
        reply = '{"tone":"neutral","items":[{"i":1,"text":"x","action":"search"}]}'
        ntq: ClassVar[dict] = {}
        usage: ClassVar[dict] = {}
        model = "t"
        provider_id = "deepseek"

    def fake_complete(messages, **_k):
        captured["messages"] = messages
        return _R()

    import core.modules.agent.core.nav.classifier as mod

    # patch via monkeypatch in caller — use direct setattr for isolation
    old = mod.complete_result
    mod.complete_result = fake_complete
    try:
        plan = clf.classify_route(
            "抱歉，深科技",
            provider_id="deepseek",
            memory_block="最近对话：\n- 用户：深发展股价\n- 助理：找不到",
        )
        assert plan is not None
        user = captured["messages"][1]["content"]
        assert "最近对话" in user
        assert "深发展" in user
        assert "用户本轮" in user
        assert "抱歉，深科技" in user
    finally:
        mod.complete_result = old
