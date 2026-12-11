"""search 二级 nav 金标：总门已是 search 之后，站内还是站外。"""

from __future__ import annotations

SEARCH_OUT_OF_APP = [
    "今天美联储加息了吗",
    "贵州茅台现在股价多少",
    "招行现价多少",
    "招商银行此刻股价",
    "法国最近骚乱对A股有影响吗",
    "网上说大盘为啥跌",
    "帮我看看今天A股大盘的表现，总结一下",
    "今天大盘表现怎么样",
    "茅台最近有啥新闻",
    "AI芯片板块现在还有投资空间吗",
]

SEARCH_IN_APP = [
    "本机有没有沪深日线数据",
    "NTQ 当前版本是多少",
    "有哪些策略",
]

SEARCH_LOCAL_ENOUGH = [
    "本机有没有沪深日线数据",
]

SEARCH_LOCAL_MISS = [
    "本机有没有某某冷门另类数据",
]
