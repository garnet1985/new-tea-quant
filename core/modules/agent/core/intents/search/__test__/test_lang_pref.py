"""外网命中语言过滤。"""

from __future__ import annotations

from core.modules.agent.core.intents.search.lang_pref import (
    filter_hits_for_lang,
    hit_matches_lang,
)
from core.modules.agent.core.intents.search.chains.reply import _compose_reply


def test_drops_arabic_tradingview_for_zh() -> None:
    hit = {
        "source": "web",
        "title": "أسهم 200011 — Shenzhen Properties",
        "snippet": "انخفض بنسبة 1.33%",
        "url": "https://ar.tradingview.com/symbols/SZSE-200011/",
    }
    assert not hit_matches_lang(hit, lang="zh_hans")


def test_keeps_eastmoney_zh() -> None:
    hit = {
        "source": "web",
        "title": "深纺织A(000045) 资金流向_东方财富网",
        "snippet": "最新价 10.2 涨跌幅 -1.2%",
        "url": "https://data.eastmoney.com/zjlx/000045.html",
    }
    assert hit_matches_lang(hit, lang="zh_hans")


def test_filter_prefers_zh_over_ar() -> None:
    rows = [
        {
            "title": "أسهم 200011",
            "snippet": "انخفض",
            "url": "https://ar.tradingview.com/x",
        },
        {
            "title": "上证指数今日表现",
            "snippet": "收跌 0.5%",
            "url": "https://finance.sina.com.cn/x",
        },
    ]
    kept = filter_hits_for_lang(rows, lang="zh_hans", limit=5)
    assert len(kept) == 1
    assert "上证" in kept[0]["title"]


def test_reply_prefers_brief_and_skips_arabic_cite() -> None:
    short = {
        "web_brief": "今日 A 股震荡收跌，上证跌约 0.5%。",
        "web_hits": [
            {
                "source": "web",
                "title": "أسهم 200011",
                "snippet": "انخفض",
                "url": "https://ar.tradingview.com/x",
            },
            {
                "source": "web",
                "title": "上证指数收评",
                "snippet": "跌 0.5%",
                "url": "https://finance.sina.com.cn/x",
            },
        ],
        "path": ["web_search"],
    }
    out = _compose_reply(short, user_text="今天A股大盘表现")
    assert "今日 A 股" in out
    assert "参考来源" in out
    assert "[上证指数收评](https://finance.sina.com.cn/x)" in out
    assert "tradingview" not in out.lower()
    assert "انخفض" not in out
