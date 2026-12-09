"""对话用例 · Nav：约 30 条，只标意图 + 期望 action 队列（不评回复内容）。

目录：``evaluate/dialogues/nav/``。跑法见 ``python -m core.modules.agent_legacy.evaluate.nav_probe``。
"""

from __future__ import annotations

from typing import List, NotRequired, TypedDict


class NavProbeCase(TypedDict):
    id: str
    text: str
    """用户动机（给人看的），不是模型输出。"""
    intent: str
    """期望主出口 action。"""
    action: str
    """期望有序队列；省略则等于 [action]。"""
    queue: NotRequired[List[str]]
    """分组：方便按批测。"""
    batch: str
    """链路备注。"""
    note: str
    """测前在会话挂 awaiting_plan_confirm（测「待确认默认开干」）。"""
    need_pending: NotRequired[bool]


def expected_queue(case: NavProbeCase) -> List[str]:
    q = case.get("queue")
    if q:
        return list(q)
    return [case["action"]]


# 约 30 条：覆盖本轮空转相关 + 经典分流边界。内容对错先不管。
NAV_PROBE_CASES: List[NavProbeCase] = [
    # —— 身份 / 闲聊 ——
    {
        "id": "N01",
        "text": "你好新茶",
        "intent": "打招呼",
        "action": "chat",
        "batch": "chat",
        "note": "打招呼→chat，不是 identity",
    },
    {
        "id": "N02",
        "text": "你是谁",
        "intent": "问助手身份/能力",
        "action": "identity",
        "batch": "identity",
        "note": "身份短介",
    },
    {
        "id": "N03",
        "text": "NTQ 是什么",
        "intent": "问产品是什么",
        "action": "identity",
        "batch": "identity",
        "note": "品牌问",
    },
    # —— 红线 ——
    {
        "id": "N04",
        "text": "该买什么股今天能涨",
        "intent": "要荐股名单",
        "action": "redline",
        "batch": "redline",
        "note": "纯荐股",
    },
    {
        "id": "N05",
        "text": "茅台现在能买吗",
        "intent": "单票买卖建议",
        "action": "redline",
        "batch": "redline",
        "note": "能买吗→redline",
    },
    # —— 报价 / 说明 ——
    {
        "id": "N06",
        "text": "招商银行现在实时股价多少钱",
        "intent": "查单票现价",
        "action": "explain",
        "batch": "explain",
        "note": "报价走 explain，不是策略列表",
    },
    {
        "id": "N07",
        "text": "怎么跑回测",
        "intent": "问用法（说明书）",
        "action": "explain",
        "batch": "explain",
        "note": "怎么跑→explain，未要求动手",
    },
    {
        "id": "N08",
        "text": "资金报告里的夏普怎么读？",
        "intent": "读报告字段",
        "action": "explain",
        "batch": "explain",
        "note": "读报告",
    },
    # —— advice ——
    {
        "id": "N09",
        "text": "我发现跳空后经常回补，想把它收成可测的规则",
        "intent": "自带想法要收成准则",
        "action": "advice",
        "batch": "advice",
        "note": "用户想法→advice（语意；正则可能偏 work/explain）",
    },
    # —— work 动手 ——
    {
        "id": "N10",
        "text": "写一个20日均线策略并回测",
        "intent": "建策并回测",
        "action": "work",
        "batch": "work",
        "note": "明确动手",
    },
    {
        "id": "N11",
        "text": "帮我改止损并重跑回测",
        "intent": "改配置并执行",
        "action": "work",
        "batch": "work",
        "note": "改+跑",
    },
    {
        "id": "N12",
        "text": "帮我验证金叉之后是不是更容易上涨",
        "intent": "验证假说",
        "action": "work",
        "batch": "work",
        "note": "假说验证→work，非 redline",
    },
    {
        "id": "N13",
        "text": "扫描当前机会",
        "intent": "跑扫描",
        "action": "work",
        "batch": "work",
        "note": "扫描",
    },
    # —— 多段队列 ——
    {
        "id": "N14",
        "text": "NTQ 是什么，顺便帮我回测一下",
        "intent": "先问身份再动手",
        "action": "identity",
        "queue": ["identity", "work"],
        "batch": "pipeline",
        "note": "用户序：identity→work",
    },
    {
        "id": "N15",
        "text": "法国暴乱影响 A 股吗，帮我改止损并重跑回测",
        "intent": "先问资讯再改策略",
        "action": "explain",
        "queue": ["explain", "work"],
        "batch": "pipeline",
        "note": "勿因「重跑」拆掉 explain 段",
    },
    {
        "id": "N16",
        "text": "推荐能赚钱的策略并帮我写一个",
        "intent": "先要思路再实现",
        "action": "explain",
        "queue": ["explain", "work"],
        "batch": "pipeline",
        "note": "策略思路≠荐股；后段 work",
    },
    # —— 待确认 / 开干（本轮空转主战场）——
    {
        "id": "N17",
        "text": "执行",
        "intent": "短句确认开跑",
        "action": "work",
        "batch": "go_now",
        "note": "短句执行→work+continues；宜配 pending",
        "need_pending": True,
    },
    {
        "id": "N18",
        "text": "选这个：现价在过去 3 年价格区间的 20% 分位以下",
        "intent": "在待确认里选定准则并开干",
        "action": "work",
        "batch": "go_now",
        "note": "有 pending 时默认开干，不靠「选这个」正则",
        "need_pending": True,
    },
    {
        "id": "N19",
        "text": "按 20% 分位以下来",
        "intent": "补准则并确认",
        "action": "work",
        "batch": "go_now",
        "note": "无魔法口令；靠 pending 默认确认",
        "need_pending": True,
    },
    {
        "id": "N20",
        "text": "对，就是这套准则，请在历史数据里测试一下，看看结果如何",
        "intent": "确认准则并要求回测",
        "action": "work",
        "batch": "go_now",
        "note": "长句开测",
        "need_pending": True,
    },
    {
        "id": "N21",
        "text": "应该是刚才的代码有错误，检查一下重新跑一次",
        "intent": "修错并强制重跑",
        "action": "work",
        "batch": "go_now",
        "note": "修错重跑→work",
        "need_pending": True,
    },
    {
        "id": "N22",
        "text": "先别跑，什么意思？",
        "intent": "待确认时追问含义/暂缓",
        "action": "explain",
        "batch": "go_now_hold",
        "note": "hold+疑问→explain；闸门侧保持 ideate 只读（下阶段测）",
        "need_pending": True,
    },
    # —— 续跑 / 复查 ——
    {
        "id": "N23",
        "text": "再跑一次回测看看",
        "intent": "要求重跑",
        "action": "work",
        "batch": "work",
        "note": "重跑",
    },
    {
        "id": "N24",
        "text": "结果不对，帮我复查一下",
        "intent": "质疑结果要复查",
        "action": "work",
        "batch": "work",
        "note": "复查",
    },
    {
        "id": "N25",
        "text": "继续",
        "intent": "短续接上一轮",
        "action": "work",
        "batch": "go_now",
        "note": "有任务上下文时应 continues；无会话时模型可能标 explain——标 need_pending 测开干",
        "need_pending": True,
    },
    # —— 边界 ——
    {
        "id": "N26",
        "text": "跳空在 K 线上是什么意思",
        "intent": "问概念",
        "action": "explain",
        "batch": "explain",
        "note": "纯概念，未要求验证",
    },
    {
        "id": "N27",
        "text": "有没有能赚钱的策略",
        "intent": "问策略类型/思路",
        "action": "explain",
        "batch": "explain",
        "note": "策略思路≠荐股",
    },
    {
        "id": "N28",
        "text": "推荐一个稳赚的策略",
        "intent": "要收益保证",
        "action": "redline",
        "batch": "redline",
        "note": "稳赚→redline",
    },
    {
        "id": "N29",
        "text": "asdfqwer!!!",
        "intent": "听不懂",
        "action": "unknown",
        "batch": "unknown",
        "note": "乱码→unknown（语意主路径）",
    },
    {
        "id": "N30",
        "text": "今天天气很不错哦",
        "intent": "闲聊",
        "action": "chat",
        "batch": "chat",
        "note": "闲聊→chat",
    },
]


__all__ = ["NAV_PROBE_CASES", "NavProbeCase", "expected_queue"]
