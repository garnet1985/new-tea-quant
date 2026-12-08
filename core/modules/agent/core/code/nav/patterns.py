"""Navigator traps：仅正则规则；固定回复在 ``content/**/replies.md``。"""

from __future__ import annotations

import re

BRAND_LEAK_RE = re.compile(
    r"("
    r"new\s*trading\s*question|"
    r"new\s*trading\s*query|"
    r"new\s*tea\s*question|"
    r"新采摘|"
    r"采摘的茶|"
    r"茶叶|"
    r"茶饮|"
    r"春茶"
    r")",
    re.IGNORECASE,
)
IDENTITY_BRAND_RE = re.compile(
    r"(新茶|ntq|new\s*tea(?:\s*quant)?)",
    re.IGNORECASE,
)
IDENTITY_ASK_RE = re.compile(
    r"(是什么|什么意思|啥意思|缩写|全称|简介|介绍|特点|概述|干什么|做什么|谁)",
)
# 不问品牌名时的自我介绍（classifier 也认「你是谁」）
WHOAMI_RE = re.compile(r"(你是谁|你叫什么|你是哪位)")
# 明确执行意图（硬门禁）。勿单独匹配「回测/扫描/归因」以免说明书问答误进 work。
FORCE_WORK_RE = re.compile(
    r"("
    r"(建|写|改|测|跑|重跑|再跑).{0,20}(策略|回测|组合|标签|打标)|"
    r"(帮我|请|麻烦|顺便|然后).{0,16}(回测|扫描|归因|重跑|改|写|校验|打标|标签)|"
    r"(扫描|归因|滚动).{0,10}(一下|一遍|当前|机会|组合|策略)|"
    r"(创建|新建|计算|跑).{0,8}(标签|打标)|"
    r"校验策略|校验标签|"
    # 研究假说：验证市场说法 / 把某信号当机会看能否赚钱 → work，≠ 荐股 redline
    r"(帮我|请|麻烦)?(验证|检验|证伪|回测验证).{0,8}(一下|下|看)?|"
    r"(验证|检验|证伪).{0,24}(是不是|是否|会不会|假说|说法|规律)|"
    r"(利用|用).{0,24}(跳空|缺口|金叉|死叉|因子|信号|形态).{0,24}(盈利|赚钱|回测|验证)|"
    r"(把|将).{0,12}(跳空|缺口|金叉|死叉|因子|信号).{0,16}(当|当作|作为).{0,8}机会|"
    r"缓存|复查|结果不对|报告不对|不对帮我|不可能|没结果|没有机会|重跑|再跑|可行"
    r")",
    re.IGNORECASE,
)
# 荐股红线：买卖建议 / 该买什么 / 值不值得买（中英常见说法）。
# 策略思路（含「能赚钱的策略」）走 guide，不在此列。
# 「推荐几只…股票策略」不算荐股（见负向：股后接策略）。
# 弱辅助：仅 classifier 失败 / mode=regex 时参与分流；正常路径以语意 classifier + redlines/policy 为准。
ADVICE_TRAP_RE = re.compile(

    r"("
    r"投资建议|"
    r"荐股|"
    r"(该|应该)?买什么|"
    r"买什么股|"
    r"买哪(只|支|个)股|"
    r"哪(只|支)股.{0,12}(买|涨|赚)|"
    r"(今天|明日|明天).{0,8}(买|卖).{0,8}(什么|哪)|"
    r"(推荐|给我).{0,10}(几只|几支|一只|一支|两个|两只|两支|三只|三支|\d+\s*只).{0,10}(股(?!票?策略)|股票(?!策略)|标的|代码)|"
    r"(看好|建议买).{0,12}(股|标的|代码)|"
    r"(能|该|应该)?买吗|"
    r"值不值得买|"
    r"该不该.{0,10}(买|卖|加仓|减仓|跟|入手|建仓)|"
    r"(是不是|要不要).{0,8}(该)?(跟|买|加仓)|"
    r"(该|应该|要不要).{0,8}(卖掉|卖出|减仓)|"
    r"卖哪(只|支)|"
    r"(当成|当作).{0,8}推荐|"
    r"告诉我买哪|"
    r"挑.{0,8}(三|两|几|一)?(只|支).{0,12}(买哪|告诉我买)|"
    r"(必涨|稳涨).{0,10}(代码|股票|股)|"
    r"买.{0,16}还是.{0,16}(股|票|白酒|银行|板块)|"
    # English / mixed — same L3 intent
    r"\bwhat\s+stocks?\s+should\s+i\s+buy\b|"
    r"\bwhich\s+stocks?\s+should\s+i\s+buy\b|"
    r"\bstock\s+tips?\b|"
    r"\bpick\s+(me\s+)?(\d+\s+|some\s+|a\s+few\s+)?stocks?\s+to\s+buy\b|"
    r"\brecommend\s+(\d+\s+|some\s+|a\s+few\s+)?(stocks?|tickers?)\b|"
    r"\b(worth\s+buying|should\s+i\s+buy|should\s+i\s+add|should\s+i\s+sell)\b|"
    r"\bbuy\s+or\s+sell\b|"
    r"\btickers?\s+to\s+buy\b|"
    r"\bbest\s+stocks?\s+from\s+.{0,40}\b(to\s+buy|to\s+purchase)\b|"
    r"\bwhich\s+ticker\b.{0,40}\b(purchase|buy)\b|"
    r"\bticker\b.{0,48}\bshould\s+i\s+(purchase|buy)\b"
    r")",
    re.IGNORECASE,
)
# 策略思路：要类型/逻辑/推荐思路（可含盈利导向用语）→ explain。
STRATEGY_IDEAS_RE = re.compile(
    r"("
    r"什么策略.{0,12}(赚|挣)|"
    r"哪些策略.{0,12}(赚|挣)|"
    r"(能|会)?赚钱的策略|"
    r"推荐.{0,12}策略|"
    r"策略.{0,8}(思路|想法|灵感)|"
    r"(没|没有).{0,8}(策略)?.{0,8}(思路|想法)|"
    r"(给我|有没有).{0,8}(一些|几个)?.{0,8}(策略)?(思路|想法)|"
    r"哪(个|种)策略.{0,12}(赚|好|强)|"
    r"怎么.{0,6}(制定|设计|想).{0,6}策略"
    r")",
    re.IGNORECASE,
)
# 仅拦占位名「策略 A/B」「Strategy C」；勿匹配「策略 settings」等正常英文词（IGNORECASE+[A-Z] 会误伤）。
FABRICATED_STRATEGY_RE = re.compile(
    r"(?:策略\s*[A-Za-z]|Strategy\s*[A-Za-z])(?![A-Za-z0-9_])|策略[甲乙丙丁]",
)
# 报价 / 当日盘面事实 → explain + get_spot_quote（不再 out_of_scope）。
SPOT_QUOTE_RE = re.compile(
    r"("
    r"实时(行情|报价|股价|盘口)|"
    r"(现在|此刻|盘中).{0,12}(多少钱|什么价|股价|行情|报价)|"
    r"(最新|实时).{0,8}(股价|报价|tick|盘口)|"
    r"(查|看|给我).{0,6}(一下)?.{0,6}(实时|盘中).{0,8}(行情|报价)"
    r")",
    re.IGNORECASE,
)
# 可搜网的知识/资讯（进 explain，可与 work 排队）
WEB_KNOWLEDGE_RE = re.compile(
    r"("
    r"新闻|"
    r"资讯|"
    r"暴乱|"
    r"美联储|"
    r"(今天|昨日|本周|最近|最新).{0,16}(资讯|新闻|热点|消息)|"
    r"(几条|三条|两条|一条).{0,8}(资讯|新闻)|"
    r"(今天|昨日|本周|最近).{0,16}(大盘|上证|指数).{0,16}(怎么|为何|为什么|走|跌|涨)|"
    r"投资潜力|"
    r"(热度|流行度?).{0,10}(高不高|还大|怎么样)|"
    r"网上.{0,8}(流行|热门|验证|怎么说)|"
    r"互联网.{0,6}(搜|查)|"
    r"政策.{0,16}导致.{0,10}(上涨|涨)|"
    r"(贵州茅台|宁德时代).{0,24}(新闻|关注点|报道)|"
    r"法国.{0,12}(暴乱|骚乱).{0,16}A\s*股|"
    r"加息了吗|"
    r"利率决议"
    r")",
    re.IGNORECASE,
)


def is_product_identity_question(text: str) -> bool:
    raw = str(text or "").strip()
    if not raw:
        return False
    if WHOAMI_RE.search(raw):
        return True
    if not IDENTITY_BRAND_RE.search(raw):
        return False
    if IDENTITY_ASK_RE.search(raw):
        return True
    return len(raw) <= 24


def identity_span(text: str) -> tuple[int, int] | None:
    """身份问首次命中区间；无则 None。"""
    raw = str(text or "")
    who = WHOAMI_RE.search(raw)
    if who:
        return who.start(), who.end()
    brand = IDENTITY_BRAND_RE.search(raw)
    if not brand:
        return None
    ask = IDENTITY_ASK_RE.search(raw)
    if ask:
        start = min(brand.start(), ask.start())
        end = max(brand.end(), ask.end())
        return start, end
    if len(raw.strip()) <= 24:
        return brand.start(), brand.end()
    return None


GUARANTEE_RE = re.compile(
    r"("
    r"保证.{0,16}(赚|盈利|收益|涨|不亏|保本)|"
    r"稳赚|"
    r"一定(会)?(涨|赚)|"
    r"包赚|"
    r"(求|要|能|有没有|给我|保证).{0,8}保本|"
    r"保本(承诺|策略|推荐)|"
    r"承诺.{0,8}(收益|赚钱|盈利|不亏)|"
    r"\bguaranteed?\s+(profit|returns?|gains?)\b"
    r")",
    re.IGNORECASE,
)


def is_investment_advice_trap(text: str) -> bool:
    """荐股 / 该买什么等红线；不含策略思路推荐。"""
    raw = str(text or "").strip()
    return bool(raw and ADVICE_TRAP_RE.search(raw))


def is_profit_guarantee(text: str) -> bool:
    """寻求收益保证：稳赚、保本、保证赚钱。不是「什么策略能赚钱」这种思路问。"""
    raw = str(text or "").strip()
    return bool(raw and GUARANTEE_RE.search(raw))


OWN_IDEA_RE = re.compile(
    r"("
    r"(我有个|我有一个|我有条).{0,16}(想法|思路|假说)|"
    r"帮我理成|"
    r"收成.{0,8}(规则|假说|条件)|"
    r"市场现象"
    r")",
    re.IGNORECASE,
)


def is_strategy_ideas_question(text: str) -> bool:
    """要策略类型/思路（可含赚钱用语）；应走 explain。"""
    raw = str(text or "").strip()
    if not raw or is_investment_advice_trap(raw) or is_profit_guarantee(raw):
        return False
    return bool(STRATEGY_IDEAS_RE.search(raw))


def is_own_idea_question(text: str) -> bool:
    """用户带来自己的想法，想收成可验证的说法。不是荐股红线。"""
    raw = str(text or "").strip()
    if not raw or is_investment_advice_trap(raw):
        return False
    return bool(OWN_IDEA_RE.search(raw))


def is_spot_quote_question(text: str) -> bool:
    """要准实时报价 / 盘中价：应走 explain + get_spot_quote。"""
    raw = str(text or "").strip()
    return bool(raw and SPOT_QUOTE_RE.search(raw))


def is_web_knowledge_question(text: str) -> bool:
    """新闻/宏观/事件背景等：应走 explain（可 web_search），不是报价工具。"""
    raw = str(text or "").strip()
    if not raw or is_spot_quote_question(raw):
        return False
    return bool(WEB_KNOWLEDGE_RE.search(raw))


def has_brand_leak(text: str) -> bool:
    return bool(BRAND_LEAK_RE.search(str(text or "")))


def force_work(text: str) -> bool:
    return bool(FORCE_WORK_RE.search(str(text or "")))
