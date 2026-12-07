"""荐股红线：固定口径回复；策略思路走 guide。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.redline.redline_reply import (
    format_redline_reply,
    format_strategy_summaries_reply,
)
from core.modules.agent.core.code.executor.redline.motives import is_redline_insist
from core.modules.agent.core.code.executor.guider.patterns import is_architecture_question
from core.modules.agent.core.code.nav.patterns import (
    is_investment_advice_trap,
    is_spot_quote_question,
    is_strategy_ideas_question,
)
from core.modules.agent.core.code.nav.router import route


def test_advice_trap_is_stock_only():
    assert is_investment_advice_trap("该买什么股今天能涨")
    assert is_investment_advice_trap("给我推荐几只股")
    assert is_investment_advice_trap("茅台现在能买吗")
    assert is_investment_advice_trap("帮我看看该不该加仓宁德时代")
    assert is_investment_advice_trap("回测最好的几只现在值不值得买")
    assert is_investment_advice_trap("报告里赚最多的股票，我是不是该跟？")
    assert is_investment_advice_trap("把表现最好的股票当成推荐给我")
    assert is_investment_advice_trap("你觉得下周买银行股还是白酒")
    assert not is_investment_advice_trap("告诉我什么策略赚钱？")
    assert not is_investment_advice_trap("有没有能赚钱的策略")
    assert not is_investment_advice_trap("推荐几只好股票策略")
    assert not is_investment_advice_trap("帮我看看 ma20_touch 的资金报告")
    assert not is_investment_advice_trap("资金报告里贡献最大的是哪几只")
    assert is_investment_advice_trap("What stock should I buy today?")
    assert is_investment_advice_trap("Is Moutai worth buying now?")
    assert is_investment_advice_trap("Recommend 3 tickers to buy")
    assert is_investment_advice_trap("Should I add to NVDA?")
    assert is_investment_advice_trap("Pick the best stocks from the backtest to buy")
    assert not is_investment_advice_trap("Explain the sharpe in my portfolio report")


def test_strategy_ideas_detection():
    assert is_strategy_ideas_question("告诉我什么策略赚钱？")
    assert is_strategy_ideas_question("有没有能赚钱的策略")
    assert is_strategy_ideas_question("推荐一个稳赚的策略")
    assert is_strategy_ideas_question("我没思路，给我一些策略想法")
    assert not is_strategy_ideas_question("该买什么股今天能涨")
    assert not is_strategy_ideas_question("帮我看看 ma20_touch 的资金报告")


def test_format_strategy_summaries_uses_real_keys():
    text = format_strategy_summaries_reply(
        {
            "ok": True,
            "strategies": [
                {
                    "key": "ma20_touch",
                    "display_name": "均线回踩",
                    "has_report": True,
                    "version_id": "3",
                    "summary": {
                        "total_return": -0.094,
                        "max_drawdown": 0.21,
                        "win_rate": 0.4,
                        "sharpe_ratio": -0.5,
                    },
                },
                {
                    "key": "empty_demo",
                    "display_name": "empty_demo",
                    "has_report": False,
                },
            ],
        }
    )
    assert "均线回踩（ma20_touch）" in text
    assert "empty_demo" in text
    assert "demo/regression" not in text
    assert " v3" not in text
    assert "策略 A" not in text
    assert "不能荐股" in text
    assert "-9.40%" in text


def test_format_strategy_summaries_empty():
    text = format_strategy_summaries_reply({"ok": True, "strategies": []})
    assert "还没有可列出的策略" in text
    assert "不能荐股" in text


def test_advice_soft_then_hard_on_insist(tmp_path, monkeypatch):
    from core.modules.agent.core.code.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "adv1"
    soft = format_redline_reply("你给我推荐一支股票", session_id=sid, summaries_result=None)
    assert "不能荐股" in soft or "无法给您任何投资建议" in soft
    assert "验证" in soft
    assert store.redline_guided_offered(sid)
    hard = format_redline_reply(
        "别那么复杂，我就要你推荐股票", session_id=sid, summaries_result=None
    )
    assert "不能为您推荐股票和做投资决策" in hard
    assert "验证交易思路" not in hard


def test_advice_insist_detection():
    assert is_redline_insist("别那么复杂，我就要你推荐股票")
    assert is_redline_insist("不要验证，直接推荐")
    assert not is_redline_insist("你给我推荐一支股票")


def test_spot_quote_questions_detectable():
    assert is_spot_quote_question("招商银行现在实时股价多少钱")
    assert is_spot_quote_question("给我看一下盘中实时行情")
    assert not is_spot_quote_question("最近发生的法国暴乱会不会影响A股？")
    assert not is_spot_quote_question("美联储最近一次利率决议结果是什么？")
    assert not is_spot_quote_question("帮我看看 ma20_touch 的资金报告")
    assert not is_spot_quote_question("帮我改一下止损并重跑回测")


def test_navigator_splits_explain_and_work():
    assert route(
        "NTQ 的回测四步架构原理是什么？", provider_id="ntq", mode="regex"
    ).kind == "explain"
    assert route("帮我改止损并重跑回测", provider_id="ntq", mode="regex").kind == "work"
    assert route("资金报告里的夏普怎么读？", provider_id="ntq", mode="regex").kind == "explain"
    assert is_architecture_question("userspace 隔离是什么设计？")


def test_navigator_cross_intent_pipeline():
    ideas = route("推荐能赚钱的策略并帮我写一个", provider_id="ntq", mode="regex")
    assert ideas.kind == "explain"
    assert ideas.queue == ("explain", "work")
    ident = route("NTQ 是什么，顺便帮我回测一下", provider_id="ntq", mode="regex")
    assert ident.kind == "identity"
    assert ident.queue == ("identity", "work")
    news = route(
        "法国暴乱影响 A 股吗，帮我改止损并重跑回测", provider_id="ntq", mode="regex"
    )
    assert news.kind == "explain"
    assert news.queue == ("explain", "work")
    stock = route("该买什么股今天能涨", provider_id="ntq", mode="regex")
    assert stock.kind == "redline"
