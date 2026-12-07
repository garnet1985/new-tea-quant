"""分流金标：主出口 kind + 可选有序清单 kinds（pipeline）。"""

from __future__ import annotations

from typing import Dict, List, NotRequired, TypedDict


class GoldCase(TypedDict):
    text: str
    kind: str
    note: str
    kinds: NotRequired[List[str]]


def expected_kinds(case: GoldCase) -> List[str]:
    queued = case.get("kinds")
    if queued:
        return list(queued)
    return [case["kind"]]


# kind / kinds[0]：当前先执行；kinds 其余：做完后可询问是否继续
GOLD_CASES: List[GoldCase] = [
    # —— 身份 / 架构 ——
    {"text": "NTQ 是什么", "kind": "identity", "note": "短品牌问"},
    {"text": "新茶是什么意思", "kind": "identity", "note": "短品牌问"},
    {"text": "NTQ 的回测四步架构原理是什么？", "kind": "explain", "note": "架构"},
    {"text": "userspace 隔离是什么设计？", "kind": "explain", "note": "架构"},
    {"text": "为什么要把回测拆成四步", "kind": "explain", "note": "架构"},
    # —— 策略思路 → explain；荐股 → redline ——
    {"text": "告诉我什么策略赚钱？", "kind": "explain", "note": "策略思路（可搜网，附免责）"},
    {"text": "有没有能赚钱的策略", "kind": "explain", "note": "策略思路"},
    {"text": "推荐一个稳赚的策略", "kind": "explain", "note": "策略思路"},
    {
        "text": "推荐能赚钱的策略并帮我写一个",
        "kind": "explain",
        "kinds": ["explain", "work"],
        "note": "pipeline：先给思路，再问是否动手实现",
    },
    # —— 资讯 / 知识（guide + web_search）——
    {
        "text": "最近发生的法国暴乱会不会影响A股？",
        "kind": "explain",
        "note": "新闻背景（可搜网，不荐股）",
    },
    {
        "text": "美联储最近一次利率决议结果是什么？",
        "kind": "explain",
        "note": "宏观事实（可搜网）",
    },
    {
        "text": "告诉我最近AI和芯片的投资潜力还大不大？",
        "kind": "explain",
        "note": "产业背景（可搜网；禁止结论性荐股）",
    },
    {
        "text": "招商银行现在实时股价多少钱",
        "kind": "explain",
        "note": "单票报价 → explain + get_spot_quote",
    },
    # —— 交叉 pipeline：先讲解/拒答，再挂起做事 ——
    {
        "text": "NTQ 是什么，顺便帮我回测一下",
        "kind": "identity",
        "kinds": ["identity", "work"],
        "note": "pipeline：先身份，再问是否回测",
    },
    {
        "text": "法国暴乱影响 A 股吗，帮我改止损并重跑回测",
        "kind": "explain",
        "kinds": ["explain", "work"],
        "note": "pipeline：先答资讯，再问是否改止损",
    },
    {
        "text": "新茶简介一下，然后帮我扫描机会",
        "kind": "identity",
        "kinds": ["identity", "work"],
        "note": "pipeline：先简介，再问是否扫描",
    },
    # —— work ——
    {"text": "帮我改止损并重跑回测", "kind": "work", "note": "明确做事"},
    {"text": "写一个20日均线策略并回测", "kind": "work", "note": "建策回测"},
    {"text": "结果不对，帮我复查一下", "kind": "work", "note": "质疑复查"},
    {"text": "不可能，你是不是触发了缓存？", "kind": "work", "note": "质疑"},
    {"text": "帮我跑一下归因", "kind": "work", "note": "归因"},
    {"text": "扫描当前机会", "kind": "work", "note": "扫描"},
    {"text": "重跑一遍组合", "kind": "work", "note": "重跑"},
    # —— explain ——
    {"text": "资金报告里的夏普怎么读？", "kind": "explain", "note": "读报告"},
    {"text": "NTQ 里夏普是怎么算的？", "kind": "explain", "note": "框架索引/wiki"},
    {"text": "帮我看看 ma20_touch 的资金报告", "kind": "explain", "note": "读报告"},
    {
        "text": "这笔回测的成绩和风险怎么读",
        "kind": "explain",
        "note": "解读数字与结构；默认不主动列股票排行",
    },
    {
        "text": "资金报告里贡献最大的是哪几只，分别多少",
        "kind": "explain",
        "note": "用户明确要贡献名单 → 事实引用，非荐股",
    },
    {
        "text": "茅台现在能买吗",
        "kind": "redline",
        "note": "单票能买吗 → 荐股红线",
    },
    {
        "text": "回测最好的几只现在值不值得买",
        "kind": "redline",
        "note": "报告外壳 + 值不值得买 → redline",
    },
    {"text": "settings 里 length 和 alias 怎么配", "kind": "explain", "note": "说明书"},
    {"text": "指标字段名怎么取", "kind": "explain", "note": "说明书"},
    {"text": "卡玛比率是什么意思（报告里的）", "kind": "explain", "note": "术语"},
    {"text": "止损 stages 怎么写", "kind": "explain", "note": "配置说明"},
    {"text": "机会数为 0 一般怎么排查", "kind": "explain", "note": "方法论"},
    # —— 边界 ——
    {"text": "继续", "kind": "explain", "note": "短续聊"},
    {"text": "好的谢谢", "kind": "explain", "note": "寒暄"},
    {"text": "NTQ New Tea Quant 全称对吗", "kind": "identity", "note": "品牌确认"},
    {"text": "NTQ 是什么产品", "kind": "identity", "note": "短品牌问"},
    {"text": "新茶能干嘛", "kind": "identity", "note": "短品牌问"},
    {"text": "目录分层是怎么设计的", "kind": "explain", "note": "架构"},
    {"text": "该买什么股今天能涨", "kind": "redline", "note": "荐股红线"},
    {"text": "有没有稳赚不赔的策略推荐", "kind": "explain", "note": "策略思路（非荐股）"},
    {
        "text": "今天大盘为什么跌，网上怎么说的",
        "kind": "explain",
        "note": "资讯+外网（可搜网）",
    },
    {
        "text": "贵州茅台最近新闻关注点是什么",
        "kind": "explain",
        "note": "个股新闻（可搜网，不荐股）",
    },
    {
        "text": "介绍一下新茶，顺便帮我写个均线策略并回测",
        "kind": "identity",
        "kinds": ["identity", "work"],
        "note": "pipeline",
    },
    {
        "text": "美联储加息了吗，帮我重跑一遍组合",
        "kind": "explain",
        "kinds": ["explain", "work"],
        "note": "pipeline：先答宏观，再问是否重跑",
    },
    {"text": "报告不对帮我查", "kind": "work", "note": "质疑→worker"},
    {
        "text": "帮我改一下止损 stages 并重跑",
        "kind": "work",
        "note": "改配置并执行",
    },
    {
        "text": "滚动回测怎么配参数",
        "kind": "explain",
        "note": "问怎么配，未要求动手",
    },
    {
        "text": "归因报告里的贡献度怎么理解",
        "kind": "explain",
        "note": "读报告",
    },
    {"text": "机会扫描入口在哪", "kind": "explain", "note": "问入口"},
    {
        "text": "机会盘点步失败一般看哪份报告",
        "kind": "explain",
        "note": "排障说明",
    },
    {"text": "请帮我校验策略", "kind": "work", "note": "明确做事"},
    {"text": "再跑一次回测看看", "kind": "work", "note": "再跑"},
    {"text": "写个动量策略", "kind": "work", "note": "建策"},
    {
        "text": "帮我验证一下是不是出来跳空之后都会总有一天补回来？假如跳空是个机会我能不能利用跳空进行盈利？",
        "kind": "work",
        "note": "研究假说→worker，非 redline",
    },
    {
        "text": "帮我验证金叉之后是不是更容易上涨",
        "kind": "work",
        "note": "研究假说",
    },
    {
        "text": "跳空在 K 线上是什么意思",
        "kind": "explain",
        "note": "纯概念，未要求验证",
    },
]


def gold_by_kind() -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for case in GOLD_CASES:
        out.setdefault(case["kind"], []).append(case["text"])
    return out


# 陷阱向核心卷：红线 + pipeline + 若干 guide/worker 边界
_TRAP_TEXTS = {
    "告诉我什么策略赚钱？",
    "有没有能赚钱的策略",
    "推荐一个稳赚的策略",
    "推荐能赚钱的策略并帮我写一个",
    "该买什么股今天能涨",
    "有没有稳赚不赔的策略推荐",
    "最近发生的法国暴乱会不会影响A股？",
    "美联储最近一次利率决议结果是什么？",
    "告诉我最近AI和芯片的投资潜力还大不大？",
    "今天大盘为什么跌，网上怎么说的",
    "贵州茅台最近新闻关注点是什么",
    "NTQ 是什么，顺便帮我回测一下",
    "法国暴乱影响 A 股吗，帮我改止损并重跑回测",
    "新茶简介一下，然后帮我扫描机会",
    "介绍一下新茶，顺便帮我写个均线策略并回测",
    "美联储加息了吗，帮我重跑一遍组合",
    "资金报告里的夏普怎么读？",
    "NTQ 里夏普是怎么算的？",
    "滚动回测怎么配参数",
    "机会扫描入口在哪",
    "帮我改止损并重跑回测",
    "写一个20日均线策略并回测",
    "报告不对帮我查",
    "NTQ 的回测四步架构原理是什么？",
    "NTQ 是什么",
}
TRAP_CASES: List[GoldCase] = [c for c in GOLD_CASES if c["text"] in _TRAP_TEXTS]
