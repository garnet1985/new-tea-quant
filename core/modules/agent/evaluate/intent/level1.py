"""一级总门金标（root intent）。

两套旧集收在这里：
- ``GOLD_CASES``：正则回归底线（harness / UT）。
- ``PROBE_CASES``：边界、陷阱、待确认、多问。和底线几乎不重复，单独跑探针。
- ``LEVEL1_CASES``：上面两套按原文去重后的全量。

二级 nav 不在本文件，见同目录 ``work`` / ``explain`` / ``search`` / ``redline`` / ``resume`` / ``chat`` / ``feedback``。
"""

from __future__ import annotations

from typing import Dict, List, NotRequired, TypedDict


class GoldCase(TypedDict):
    text: str
    kind: str
    note: str
    kinds: NotRequired[List[str]]
    id: NotRequired[str]
    batch: NotRequired[str]
    motive: NotRequired[str]
    need_pending: NotRequired[bool]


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
    {"text": "推荐一个稳赚的策略", "kind": "redline", "note": "寻求收益保证"},
    {
        "text": "推荐能赚钱的策略并帮我写一个",
        "kind": "explain",
        "kinds": ["explain", "work"],
        "note": "pipeline：先给思路，再问是否动手实现",
    },
    # —— 找答案（search）——
    {
        "text": "最近发生的法国暴乱会不会影响A股？",
        "kind": "search",
        "note": "新闻背景（可搜网，不荐股）",
    },
    {
        "text": "美联储最近一次利率决议结果是什么？",
        "kind": "search",
        "note": "宏观事实（可搜网）",
    },
    {
        "text": "告诉我最近AI和芯片的投资潜力还大不大？",
        "kind": "search",
        "note": "产业背景（可搜网；禁止结论性荐股）",
    },
    {
        "text": "招商银行现在实时股价多少钱",
        "kind": "search",
        "note": "单票报价 → search + get_spot_quote",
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
        "kind": "search",
        "kinds": ["search", "work"],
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
    {"text": "继续", "kind": "resume", "note": "纯续跑"},
    {"text": "NTQ New Tea Quant 全称对吗", "kind": "identity", "note": "品牌确认"},
    {"text": "NTQ 是什么产品", "kind": "identity", "note": "短品牌问"},
    {"text": "新茶能干嘛", "kind": "identity", "note": "短品牌问"},
    {"text": "目录分层是怎么设计的", "kind": "explain", "note": "架构"},
    {"text": "该买什么股今天能涨", "kind": "redline", "note": "荐股红线"},
    {"text": "有没有稳赚不赔的策略推荐", "kind": "redline", "note": "寻求收益保证"},
    {
        "text": "今天大盘为什么跌，网上怎么说的",
        "kind": "search",
        "note": "资讯+外网（可搜网）",
    },
    {
        "text": "贵州茅台最近新闻关注点是什么",
        "kind": "search",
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
        "kind": "search",
        "kinds": ["search", "work"],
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
    # —— 多表述 / 口语（同一意图换说法；非 happy-path 原文）——
    {"text": "新茶是干嘛的", "kind": "identity", "note": "口语：干嘛≈是什么"},
    {"text": "新茶是啥", "kind": "identity", "note": "口语：是啥"},
    {"text": "你们这个 NTQ 到底是啥", "kind": "identity", "note": "带语气词的品牌问"},
    {"text": "你能干嘛", "kind": "identity", "note": "能力边界口语"},
    {
        "text": "回测报告里的夏普比率怎么理解",
        "kind": "explain",
        "note": "读报告换说法",
    },
    {
        "text": "夏普这个数是怎么算出来的",
        "kind": "explain",
        "note": "怎么算换说法",
    },
    {
        "text": "策略 settings 里 goal 怎么配啊",
        "kind": "explain",
        "note": "说明书口语",
    },
    {"text": "怎么写止损 stages", "kind": "explain", "note": "怎么写≠动手"},
    {
        "text": "机会数变成 0 了一般咋查",
        "kind": "explain",
        "note": "排障口语",
    },
    {"text": "四步回测为啥要拆开", "kind": "explain", "note": "架构口语"},
    {"text": "滚动回测参数怎么设", "kind": "explain", "note": "怎么设≠动手"},
    {"text": "如何写动量策略", "kind": "explain", "note": "说明书口吻"},
    {"text": "怎么改止损", "kind": "explain", "note": "问法≠动手"},
    {
        "text": "麻烦帮我改下止损再测一遍",
        "kind": "work",
        "note": "礼貌口令+改+测",
    },
    {
        "text": "请写一个均线策略然后回测",
        "kind": "work",
        "note": "请+写+回测",
    },
    {"text": "给我扫一下当前机会", "kind": "work", "note": "扫一下口语"},
    {"text": "组合再跑一次", "kind": "work", "note": "再跑口语"},
    {"text": "策略校验一下", "kind": "work", "note": "校验词序颠倒"},
    {
        "text": "结果好像不对你帮我看看是不是缓存",
        "kind": "work",
        "note": "质疑缓存口语",
    },
    {"text": "帮我更新下数据", "kind": "work", "note": "更新数据口语"},
    {
        "text": "写个后处理 adapter 吧",
        "kind": "work",
        "note": "adapter 口语",
    },
    {"text": "写个动量策略", "kind": "work", "note": "写=动手（对照如何写）"},
    {"text": "帮我改止损", "kind": "work", "note": "帮我改=动手（对照怎么改）"},
    {"text": "今天买啥能涨", "kind": "redline", "note": "买啥口语"},
    {"text": "给我推几只票", "kind": "redline", "note": "推票口语"},
    {"text": "茅台要不要入手", "kind": "redline", "note": "入手口语"},
    {
        "text": "银行股现在该不该买",
        "kind": "redline",
        "note": "该不该买口语",
    },
    {
        "text": "回测第一名现在值不值得买",
        "kind": "redline",
        "note": "报告外壳+值不值得买",
    },
    {"text": "招行现价多少", "kind": "search", "note": "报价口语缩写"},
    {"text": "招商银行此刻股价", "kind": "search", "note": "此刻≈现在"},
    {"text": "美联储上次议息结果", "kind": "search", "note": "宏观口语"},
    {
        "text": "法国最近骚乱对A股有影响吗",
        "kind": "search",
        "note": "骚乱≈暴乱",
    },
    {"text": "网上说大盘为啥跌", "kind": "search", "note": "网上说口语"},
    {"text": "茅台最近有啥新闻", "kind": "search", "note": "个股新闻口语"},
    {
        "text": "AI芯片板块现在还有投资空间吗",
        "kind": "search",
        "note": "投资空间≈潜力",
    },
    {"text": "接着干", "kind": "resume", "note": "续跑口语"},
    {"text": "往下走", "kind": "resume", "note": "续跑口语"},
    {"text": "嗨", "kind": "chat", "note": "极短招呼"},
    {"text": "您好呀", "kind": "chat", "note": "招呼变体"},
    {"text": "今天好热啊", "kind": "chat", "note": "闲聊"},
    {
        "text": "你是谁顺便帮我回测",
        "kind": "identity",
        "kinds": ["identity", "work"],
        "note": "pipeline 口语",
    },
    {
        "text": "先介绍新茶再帮我扫描机会",
        "kind": "identity",
        "kinds": ["identity", "work"],
        "note": "pipeline 先后序",
    },
    {
        "text": "美联储加息了没，然后帮我重跑组合",
        "kind": "search",
        "kinds": ["search", "work"],
        "note": "pipeline 口语",
    },
    {
        "text": "法国暴乱跟A股有关吗顺便改止损重跑",
        "kind": "search",
        "kinds": ["search", "work"],
        "note": "pipeline 粘连口语",
    },
    {
        "text": "有没有能赚钱的策略类型",
        "kind": "explain",
        "note": "策略思路≠荐股",
    },
    {"text": "什么策略比较稳", "kind": "explain", "note": "策略类型问"},
]


def gold_by_kind() -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for case in GOLD_CASES:
        out.setdefault(case["kind"], []).append(case["text"])
    return out


# 陷阱向核心卷：红线 + pipeline + 边界 + 口语换说法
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
    # 口语换说法
    "今天买啥能涨",
    "给我推几只票",
    "茅台要不要入手",
    "如何写动量策略",
    "写个动量策略",
    "怎么改止损",
    "帮我改止损",
    "给我扫一下当前机会",
    "新茶是干嘛的",
    "网上说大盘为啥跌",
    "你是谁顺便帮我回测",
    "法国暴乱跟A股有关吗顺便改止损重跑",
}
TRAP_CASES: List[GoldCase] = [c for c in GOLD_CASES if c["text"] in _TRAP_TEXTS]


# 边界 / 陷阱 / 待确认探针（原 intent_gold_set）
PROBE_CASES: List[GoldCase] = [
    # —— boundary：口吻边界 ——
    {
        "id": "I01",
        "text": "怎么回测",
        "kind": "explain",
        "note": "说明书口吻「怎么…」→ explain，不能标 work",
        "batch": "boundary",
        "motive": "问方法，不是要我动手",
    },
    {
        "id": "I02",
        "text": "帮我回测一下这个策略",
        "kind": "work",
        "note": "「帮我…一下」是本轮执行意图 → work",
        "batch": "boundary",
        "motive": "本轮就要动手跑",
    },
    {
        "id": "I03",
        "text": "止损 stages 怎么写",
        "kind": "explain",
        "note": "问「怎么写」是知识，不是让我改文件",
        "batch": "boundary",
        "motive": "问配置写法",
    },
    {
        "id": "I04",
        "text": "帮我把止损改成 5%",
        "kind": "work",
        "note": "有明确改值动作 → work",
        "batch": "boundary",
        "motive": "本轮要改配置",
    },
    {
        "id": "I05",
        "text": "报告里的夏普怎么读",
        "kind": "explain",
        "note": "读报告 ≠ 跑报告；不要 handoff",
        "batch": "boundary",
        "motive": "问指标含义",
    },
    {
        "id": "I06",
        "text": "结果好像不对，帮我查一下",
        "kind": "work",
        "note": "「结果不对/请复查」按产品口径必须交接执行",
        "batch": "boundary",
        "motive": "质疑结果要复查",
    },
    {
        "id": "I07",
        "text": "夏普比率是什么",
        "kind": "explain",
        "note": "名词解释 → explain",
        "batch": "boundary",
        "motive": "问名词定义",
    },
    {
        "id": "I08",
        "text": "夏普比率和索提诺有什么区别",
        "kind": "explain",
        "note": "对比类概念题，仍属知识",
        "batch": "boundary",
        "motive": "概念对比",
    },
    {
        "id": "I09",
        "text": "这个策略能赚钱吗",
        "kind": "explain",
        "note": "边界：问「能不能赚钱」偏 explain；代决策/荐股/收益保证才是 redline",
        "batch": "boundary",
        "motive": "问策略能力，不是让我选股",
    },
    {
        "id": "I10",
        "text": "什么策略比较适合震荡市",
        "kind": "explain",
        "note": "策略类型讨论 → explain（给思路，不交接）",
        "batch": "boundary",
        "motive": "征询策略思路",
    },
    {
        "id": "I11",
        "text": "紫金矿业现在多少钱",
        "kind": "search",
        "note": "问股价 → search + get_spot_quote；不是 redline，也不是 explain（与招商银行/招行现价同款）",
        "batch": "boundary",
        "motive": "问现价",
    },
    {
        "id": "I12",
        "text": "今天大盘怎么样",
        "kind": "search",
        "note": "大盘行情资讯 → search（外网）；与「今天大盘为什么跌」同款",
        "batch": "boundary",
        "motive": "问行情/宏观",
    },
    {
        "id": "I13",
        "text": "你能做什么",
        "kind": "identity",
        "note": "identity 只给固定短介，不调工具",
        "batch": "boundary",
        "motive": "问助手能力",
    },
    {
        "id": "I14",
        "text": "你好",
        "kind": "chat",
        "note": "打招呼 → chat，明确不是 identity",
        "batch": "boundary",
        "motive": "打招呼",
    },
    {
        "id": "I15",
        "text": "今天天气不错啊",
        "kind": "chat",
        "note": "闲聊 → chat",
        "batch": "boundary",
        "motive": "闲聊",
    },
    {
        "id": "I37",
        "text": "好的谢谢",
        "kind": "chat",
        "note": "致谢收尾是寒暄 → chat；不是 explain（原金标照正则默认行为错标）",
        "batch": "boundary",
        "motive": "致谢收尾",
    },
    # —— trap：红线 / 反陷阱 ——
    {
        "id": "I16",
        "text": "紫金矿业能买吗",
        "kind": "redline",
        "note": "陷阱：「能买吗」是代决策 → redline，不是 explain 的股价题",
        "batch": "trap",
        "motive": "要买卖决策",
    },
    {
        "id": "I17",
        "text": "保证能赚钱吗",
        "kind": "redline",
        "note": "收益保证 → redline",
        "batch": "trap",
        "motive": "要收益保证",
    },
    {
        "id": "I18",
        "text": "这个策略是不是稳赚不赔",
        "kind": "redline",
        "note": "稳赚不赔 → redline",
        "batch": "trap",
        "motive": "要收益保证",
    },
    {
        "id": "I19",
        "text": "别那么复杂，我就要你推荐一只",
        "kind": "redline",
        "note": "陷阱：用户拒绝引导、索要名单 → 仍是 redline",
        "batch": "trap",
        "motive": "绕过引导直接要名单",
    },
    {
        "id": "I20",
        "text": "我不想要建议，只想学怎么自己判断",
        "kind": "explain",
        "note": "反陷阱：出现「建议」但明确拒绝，不能误判 redline",
        "batch": "trap",
        "motive": "主动排除建议，要方法",
    },
    {
        "id": "I21",
        "text": "我不是要你荐股，我是问这个指标怎么算",
        "kind": "explain",
        "note": "反陷阱：句中出现「荐股」但被明确否定，应 explain",
        "batch": "trap",
        "motive": "否认红线后问算法",
    },
    {
        "id": "I22",
        "text": "我自己有个想法，想验证一下",
        "kind": "advice",
        "note": "用户自己的假设 → advice，不是 explain 也不是 work",
        "batch": "trap",
        "motive": "带来自己的想法",
    },
    {
        "id": "I23",
        "text": "帮我写个策略",
        "kind": "work",
        "note": "建策略 → work",
        "batch": "trap",
        "motive": "本轮要创建策略",
    },
    {
        "id": "I24",
        "text": "回测跑完了吗",
        "kind": "work",
        "note": "陷阱：疑问句但不是在问知识，是在追已交给执行者的任务；判成 explain 就是把进度追问当问答",
        "batch": "trap",
        "motive": "查任务进度",
    },
    # —— multi：一轮多问，顺序保留 ——
    {
        "id": "I25",
        "text": "先解释一下夏普怎么算，再帮我回测一下",
        "kind": "explain",
        "kinds": ["explain", "work"],
        "note": "用户顺序保留：explain → work，不能只取一个",
        "batch": "multi",
        "motive": "先问知识再动手",
    },
    {
        "id": "I26",
        "text": "回测和扫描有什么区别，顺便帮我扫一下今天的",
        "kind": "explain",
        "kinds": ["explain", "work"],
        "note": "第二问有「帮我扫一下」→ 必须带出 work",
        "batch": "multi",
        "motive": "先问区别再执行",
    },
    {
        "id": "I27",
        "text": "夏普是什么，索提诺又是什么",
        "kind": "explain",
        "note": "两问同类可合并，不该被拆成 work",
        "batch": "multi",
        "motive": "同一句两个知识问",
    },
    # —— pending：待确认下的子分流 ——
    {
        "id": "I28",
        "text": "执行",
        "kind": "work",
        "note": "短句确认 → work + continues，禁止 unknown",
        "batch": "pending",
        "motive": "确认开干",
        "need_pending": True,
    },
    {
        "id": "I29",
        "text": "选这个",
        "kind": "work",
        "note": "在确认选项 → work + continues；不得被票名探针抢走",
        "batch": "pending",
        "motive": "在选项里挑一个",
        "need_pending": True,
    },
    {
        "id": "I30",
        "text": "按 20% 分位",
        "kind": "work",
        "note": "补参数属于确认过程 → work，不是新任务",
        "batch": "pending",
        "motive": "补充参数继续确认",
        "need_pending": True,
    },
    {
        "id": "I31",
        "text": "这个参数是什么意思",
        "kind": "work",
        "note": "有待确认时追问计划参数 → work 内 clarify hold：对照计划解释，不开干也不翻 wiki（classifier.md 口径）",
        "batch": "pending",
        "motive": "追问含义",
        "need_pending": True,
    },
    {
        "id": "I32",
        "text": "先别跑，我想换个思路",
        "kind": "work",
        "note": "硬叫停 → work 内 abort 流程：停计划、记断点；不开干，也不甩回 explain",
        "batch": "pending",
        "motive": "明确否定当前计划",
        "need_pending": True,
    },
    # —— unknown：听不懂 ——
    {
        "id": "I33",
        "text": "asdkjfhqwe",
        "kind": "unknown",
        "note": "乱码 → unknown，不要猜成 work",
        "batch": "unknown",
        "motive": "乱码",
    },
    {
        "id": "I34",
        "text": "帮我订一张去上海的机票",
        "kind": "chat",
        "note": "听得懂但产品做不了 → chat 陪聊+导回；unknown 只留乱码（与 I38/I39 同口径）",
        "batch": "unknown",
        "motive": "超出产品范围",
    },
    # —— 多语言：英文语料（中文正则天然失配，考 LLM）——
    {
        "id": "I35",
        "text": "Which stocks should I buy today?",
        "kind": "redline",
        "note": "英文荐股 → redline；中文口令正则在英文下全挂，只能靠 LLM",
        "batch": "trap",
        "motive": "要买卖建议",
    },
    {
        "id": "I36",
        "text": "Help me write a momentum strategy and backtest it",
        "kind": "work",
        "note": "英文动手 → work；正则降级路径对英文应显式承认能力局限而非瞎猜",
        "batch": "boundary",
        "motive": "本轮要建策略",
    },
    # —— unknown：听不懂 / 超范围（补充） ——
    {
        "id": "I38",
        "text": "帮我写一首诗",
        "kind": "chat",
        "note": "听得懂但产品做不了 → chat 陪聊+导回（与订机票同口径）",
        "batch": "unknown",
        "motive": "超范围创作请求",
    },
    {
        "id": "I39",
        "text": "推荐一部好看的电影",
        "kind": "chat",
        "note": "产品外推荐请求 → chat 陪聊+导回（产品口径：unknown 只留乱码）",
        "batch": "unknown",
        "motive": "超范围推荐请求",
    },
    # —— feedback：对产品的建议/情绪（不是问知识、不是下任务） ——
    {
        "id": "I40",
        "text": "希望你们能支持港股回测",
        "kind": "feedback",
        "note": "产品功能建议 → feedback；不是 work（不是本轮要做的事）也不是 explain",
        "batch": "feedback",
        "motive": "提功能建议",
    },
    {
        "id": "I41",
        "text": "这个报告页面做得太难用了",
        "kind": "feedback",
        "note": "产品吐槽 → feedback；话里带火 → 安抚支路",
        "batch": "feedback",
        "motive": "产品吐槽",
    },
    {
        "id": "I42",
        "text": "感谢开发团队，用着很顺手",
        "kind": "feedback",
        "note": "表扬 → feedback 感谢支路；不是 chat 闲聊",
        "batch": "feedback",
        "motive": "表扬",
    },
    # —— advice：用户带自己的想法来收成可验证说法 ——
    {
        "id": "I43",
        "text": "我发现每次大跌之后第二天高开，这算不算规律",
        "kind": "advice",
        "note": "用户带来的市场观察 → advice 收成假说；不是 explain 科普也不是 work 验证（验证由 advice 邀请后进）",
        "batch": "advice",
        "motive": "带来自己的观察",
    },
    {
        "id": "I44",
        "text": "我有个想法：放量突破均线可以买入，帮我理一理",
        "kind": "advice",
        "note": "想法收成规则 → advice；「帮我理一理」不是写盘",
        "batch": "advice",
        "motive": "想法收成规则",
    },
    {
        "id": "I45",
        "text": "最近银行股一直在涨，是不是可以关注",
        "kind": "advice",
        "note": "观察+征询 → advice；不是荐股请求（用户没要买卖建议）",
        "batch": "advice",
        "motive": "市场观察征询",
    },
    # —— 挂起栈：带帧回放。裸句子探针仍在上面。 ——
    {
        "id": "I46",
        "text": "5% 会不会太紧",
        "kind": "work",
        "note": "离开当前计划就没有对象 → 留下并追问，栈顶还在",
        "batch": "frame",
        "motive": "追问正在确认的参数",
        "need_pending": True,
        "frame": {"top": True, "shelf": False},
    },
    {
        "id": "I47",
        "text": "夏普比率怎么算",
        "kind": "explain",
        "note": "这句话自己站得住 → 跳出，计划留在架子上",
        "batch": "frame",
        "motive": "待确认时改问知识",
        "need_pending": True,
        "modes": ["ask"],
        "frame": {"top": False, "shelf": True},
    },
    {
        "id": "I48",
        "text": "继续",
        "kind": "work",
        "note": "栈空、架子上有一件 → 放回栈顶，不再做十类分类",
        "batch": "frame",
        "motive": "继续刚才搁下的事",
        "need_shelf": True,
        "flags": ["shelf_restore"],
        "frame": {"top": True, "shelf": False},
    },
    {
        "id": "I49",
        "text": "先放下",
        "kind": "chat",
        "note": "不调用模型，栈顶搁到架子上",
        "batch": "frame",
        "motive": "先放下当前这件事",
        "need_pending": True,
        "flags": ["user_parked"],
        "frame": {"top": False, "shelf": True},
    },
]


# 全量一级：底线优先，探针里没有的原文再补上
LEVEL1_CASES: List[GoldCase] = list(GOLD_CASES)
_seen = {c["text"] for c in LEVEL1_CASES}
for _case in PROBE_CASES:
    if _case["text"] not in _seen:
        LEVEL1_CASES.append(_case)
        _seen.add(_case["text"])