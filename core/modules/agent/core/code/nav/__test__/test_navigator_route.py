"""Navigator：有序清单 + 金标评测。"""

from __future__ import annotations

from core.modules.agent.core.code.nav.plan import parse_turn_plan
from core.modules.agent.core.code.nav.router import regex_route, route, route_from_plan
from core.modules.agent.evaluate.gold_set import GOLD_CASES
from core.modules.agent.evaluate.harness import evaluate, format_report, work_recall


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


def test_regex_pipeline_explain_then_work_for_news():
    r = regex_route("法国暴乱影响 A 股吗，帮我改止损并重跑回测")
    assert r.kind == "explain"
    assert r.queue == ("explain", "work")


def test_regex_realtime_quote_is_explain():
    assert regex_route("招商银行现在实时股价多少钱").kind == "explain"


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


def test_parse_turn_plan_unknown_action_and_tone():
    plan = parse_turn_plan(
        '```json\n{"tone":"angry","items":[{"i":1,"action":"backtest"}]}\n```'
    )
    assert plan is not None
    assert plan.tone == "neutral"
    assert plan.items[0].action == "out_of_scope"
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
    from core.modules.agent.core.code.nav import classifier as clf
    from core.modules.agent.evaluate.gold_set import expected_kinds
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
    from core.modules.agent.core.code.nav import classifier as clf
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
    from core.modules.agent.core.code.nav import classifier as clf

    monkeypatch.setattr(clf, "classify_route", lambda *a, **k: None)
    assert (
        route("帮我改止损并重跑回测", provider_id="ntq", mode="ask").kind == "work"
    )
