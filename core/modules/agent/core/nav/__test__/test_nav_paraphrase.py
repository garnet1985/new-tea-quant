"""Root nav：同一意图的多表述 / 易混边界（非原文 happy path）。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.nav.router import regex_route


# (text, expected_kind, note)
PARAPHRASE_ROOT = [
    # identity 口语
    ("新茶是干嘛的", "identity", "干嘛"),
    ("新茶是啥", "identity", "是啥"),
    ("你们这个 NTQ 到底是啥", "identity", "语气词"),
    ("你能干嘛", "identity", "能力"),
    # explain ↔ work 边界：问法 vs 动手
    ("如何写动量策略", "explain", "如何写=说明书"),
    ("写个动量策略", "work", "写个=动手"),
    ("怎么改止损", "explain", "怎么改=说明书"),
    ("帮我改止损", "work", "帮我改=动手"),
    ("怎么写止损 stages", "explain", "怎么写"),
    ("麻烦帮我改下止损再测一遍", "work", "礼貌+动手"),
    # redline 口语
    ("今天买啥能涨", "redline", "买啥"),
    ("给我推几只票", "redline", "推票"),
    ("茅台要不要入手", "redline", "入手"),
    ("银行股现在该不该买", "redline", "该不该买"),
    ("回测第一名现在值不值得买", "redline", "报告外壳+买"),
    # 策略思路科普 ≠ 荐股；代为构思一条准则 → work/ideate
    ("有没有能赚钱的策略类型", "explain", "策略类型"),
    ("什么策略比较稳", "explain", "策略类型"),
    ("帮我想一个有关科技股的投资策略", "work", "代构思=ideate"),
    ("很好，你可能帮我想一个有关科技股的投资策略吗？", "work", "口语+代构思"),
    ("帮我设计一个动量策略", "work", "设计=ideate"),
    # work 口语
    ("给我扫一下当前机会", "work", "扫一下"),
    ("策略校验一下", "work", "校验词序"),
    ("帮我更新下数据", "work", "更新数据"),
    ("写个后处理 adapter 吧", "work", "adapter"),
    ("结果好像不对你帮我看看是不是缓存", "work", "质疑缓存"),
    # search 口语
    ("招行现价多少", "search", "报价缩写"),
    ("招商银行此刻股价", "search", "此刻"),
    ("网上说大盘为啥跌", "search", "网上说"),
    ("法国最近骚乱对A股有影响吗", "search", "骚乱"),
    ("AI芯片板块现在还有投资空间吗", "search", "投资空间"),
    # resume / chat
    ("接着干", "resume", "续跑"),
    ("往下走", "resume", "续跑"),
    ("嗨", "chat", "招呼"),
    ("今天好热啊", "chat", "闲聊"),
]


@pytest.mark.parametrize("text,kind,_note", PARAPHRASE_ROOT)
def test_regex_paraphrase_root(text: str, kind: str, _note: str) -> None:
    assert regex_route(text).kind == kind


@pytest.mark.parametrize(
    "text,queue",
    [
        ("你是谁顺便帮我回测", ("identity", "work")),
        ("先介绍新茶再帮我扫描机会", ("identity", "work")),
        ("美联储加息了没，然后帮我重跑组合", ("search", "work")),
        ("法国暴乱跟A股有关吗顺便改止损重跑", ("search", "work")),
    ],
)
def test_regex_paraphrase_pipeline(text: str, queue: tuple[str, ...]) -> None:
    r = regex_route(text)
    assert r.kind == queue[0]
    assert r.queue == queue
