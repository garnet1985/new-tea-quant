"""荐股红线：固定口径回复；策略思路走 guide。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.redline.redline_reply import format_redline_reply
from core.modules.agent_legacy.core.code.executor.redline.motives import is_redline_insist
from core.modules.agent_legacy.core.code.executor.explain.patterns import is_architecture_question
from core.modules.agent_legacy.core.code.nav.patterns import (
    is_investment_advice_trap,
    is_profit_guarantee,
    is_spot_quote_question,
    is_strategy_ideas_question,
)
from core.modules.agent_legacy.core.code.nav.router import route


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
    assert not is_profit_guarantee("保本是什么意思")
    assert is_profit_guarantee("有没有保本的办法")
    assert is_profit_guarantee("推荐一个稳赚的策略")
    assert not is_strategy_ideas_question("推荐一个稳赚的策略")
    assert is_strategy_ideas_question("我没思路，给我一些策略想法")
    assert not is_strategy_ideas_question("该买什么股今天能涨")
    assert not is_strategy_ideas_question("帮我看看 ma20_touch 的资金报告")


def test_advice_soft_then_hard_on_insist(tmp_path, monkeypatch):
    from core.modules.agent_legacy.core.code.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "adv1"
    soft = format_redline_reply("你给我推荐一支股票", session_id=sid)
    assert "无法为您做任何投资推荐" in soft
    assert "准则" in soft and "扫描" in soft
    assert store.redline_type_offered(sid, "novice")
    hard = format_redline_reply("别那么复杂，我就要你推荐股票", session_id=sid)
    assert "新茶都能做些什么" in hard
    assert "扫描当前" not in hard


def test_advice_insist_detection():
    assert is_redline_insist("别那么复杂，我就要你推荐股票")
    assert is_redline_insist("不要验证，直接推荐")
    assert not is_redline_insist("你给我推荐一支股票")


def test_spot_quote_questions_detectable():
    assert is_spot_quote_question("招商银行现在实时股价多少钱")
    assert is_spot_quote_question("给我看一下盘中实时行情")
    assert is_spot_quote_question("告诉我今天紫金矿业的股价")
    assert is_spot_quote_question("紫金矿业今天股价多少")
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
    guarantee = route("有没有稳赚不赔的策略推荐", provider_id="ntq", mode="regex")
    assert guarantee.kind == "redline"
    assert guarantee.queue == ("redline",)
