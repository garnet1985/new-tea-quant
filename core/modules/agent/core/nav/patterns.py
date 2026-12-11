"""Navigator traps：正则规则集。

**角色边界（LLM 全权语义后）**：本模块的正则是「降级/评测语料」，不是语义引擎——
- 主路径仅允许消费**非语义**入口：``is_resume_utterance``（封闭集 fullmatch）、
  ``is_name_correction`` / ``is_bare_symbol_probe``（探针形状守卫）、
  ``is_profit_guarantee``（红线安全网，只加不减）
- 语义匹配（``FORCE_WORK_RE`` / ``ADVICE_TRAP_RE`` / 闲聊 / 报价 / 资讯…）
  只在降级路径 ``regex_route``（mode=regex / 无 provider / LLM 失败）与评测基线里生效
- **禁止**新增任何「用正则改写模型语义结果」的调用方
- 正则按中文口语句式手写，英文/混合语料天然失配——这是降级基线的已知局限

固定回复在 ``intents/<intent>/prompts/replies.md``。
"""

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
    r"(是什么|什么意思|啥意思|缩写|全称|简介|介绍|特点|概述|干什么|做什么|干嘛|是啥|谁)",
)
# 不问品牌名时的自我介绍 / 能力边界（对助理说「你能做什么」= identity）
WHOAMI_RE = re.compile(
    r"(你是谁|你叫什么|你是哪位|你能做什么|你能干嘛|你会什么|你有什么能力)"
)
# 打招呼 → chat（勿 identity 甩能力介绍）
GREETING_RE = re.compile(
    r"^("
    r"(你好|您好|嗨|哈喽|hello|hi|hey)"
    r"([啊呀吗么]|新茶|ntq|new\s*tea(?:\s*quant)?)?"
    r"|"
    r"在吗|在不在|早上好|下午好|晚上好|早安|午安|晚安"
    r")[\s！!。.~～？?]*$",
    re.IGNORECASE,
)
# 产品外闲聊 → chat（天气/心情等；听得懂但不办事；勿 unknown、勿进 work）
CHATTY_RE = re.compile(
    r"("
    r"天气|下雨|下雪|好热|好冷|好闷|台风|"
    r"心情|好累|好无聊|吃了吗|吃了没|周末愉快|节日快乐|"
    r"今天很不错|今天不错哦|今天很不好"
    r")",
    re.IGNORECASE,
)
# 明确执行意图（硬门禁）。勿单独匹配「回测/扫描/归因」以免说明书问答误进 work。
FORCE_WORK_RE = re.compile(
    r"("
    r"(建|写|改|测|跑|重跑|再跑|重新跑).{0,20}(策略|回测|组合|标签|打标|对照|对比)|"
    r"(建|写成|做成|建成).{0,12}(对照|对比|比较)|"
    r"(对照|对比|比较).{0,12}(建|写|跑|测|一起)|"
    # 请助理代为构思一条可验证准则 → work/ideate（≠「什么策略能赚钱」说明书）
    r"(帮我|请|麻烦|可不可以|能不能).{0,16}(想|设计|构思|琢磨).{0,12}(一个|一条|个)?.{0,24}策略|"
    r"(想|设计|构思).{0,4}(一个|一条|个).{0,24}(投资)?策略|"
    r"(帮我|请|麻烦|顺便|然后|也).{0,20}(回测|扫描|归因|重跑|重新跑|改|写|校验|打标|标签|建成|对照|对比|测试|验证)|"
    r"(历史|本机).{0,12}(数据)?.{0,8}(里|上)?.{0,8}(测试|验证|回测)|"
    r"(测试|验证).{0,6}(一下|下).{0,12}(结果|看看)?|"
    r"(扫描|扫一下|扫一扫|扫下|归因|滚动).{0,10}(一下|一遍|当前|机会|组合|策略)|"
    r"(创建|新建|计算|跑).{0,8}(标签|打标|adapter|适配器)|"
    r"(写|做成).{0,8}(后处理)?.{0,6}(adapter|适配器)|"
    r"校验策略|校验标签|策略校验|标签校验|"
    r"(帮我|请|麻烦).{0,12}(更新|刷新).{0,8}(一下|下)?(数据|行情|库)|"
    # 研究假说：验证市场说法 / 把某信号当机会看能否赚钱 → work，≠ 荐股 redline
    r"(帮我|请|麻烦)?(验证|检验|证伪|回测验证).{0,8}(一下|下|看)?|"
    r"(验证|检验|证伪).{0,24}(是不是|是否|会不会|假说|说法|规律)|"
    r"(利用|用).{0,24}(跳空|缺口|金叉|死叉|因子|信号|形态).{0,24}(盈利|赚钱|回测|验证)|"
    r"(把|将).{0,12}(跳空|缺口|金叉|死叉|因子|信号).{0,16}(当|当作|作为).{0,8}机会|"
    # 修错重跑（「重新跑」≠「重跑」）
    r"重新(跑|测|执行)|再(跑|测)(一次|一遍)|"
    r"(有错误|报错|出错).{0,24}(检查|改|修|跑)|"
    r"检查.{0,12}(重新|再)?(跑|测)|"
    r"缓存|复查|结果不对|报告不对|不对帮我|不可能|没结果|没有机会|重跑|再跑|可行"
    r")",
    re.IGNORECASE,
)
# 说明书 / 用法问答（C5）：与 FORCE_WORK 同句时优先 explain，除非已有强动手口令。
MANUAL_ASK_RE = re.compile(
    r"("
    r"是什么意思|什么意思|啥意思|什么叫|指的是什么|"
    r"怎么读|如何读|怎么看|如何看|怎么用|如何用|"
    r"怎么配|如何配|怎么配置|如何配置|怎么设置|如何设置|"
    r"怎么跑|如何跑|怎么写|如何写|怎样写|怎样跑|"
    r"说明书|文档里|wiki|有什么区别|和.{0,6}区别"
    r")",
    re.IGNORECASE,
)
_STRONG_WORK_RE = re.compile(
    r"("
    r"(帮我|请|麻烦|顺便).{0,20}(回测|扫描|归因|重跑|重新跑|校验|打标|建成|对照|对比)|"
    r"(建|写成|做成|建成).{0,12}(对照|对比|比较|策略)|"
    r"(创建|新建).{0,8}(策略|标签)|"
    r"(帮我|请|麻烦|可不可以|能不能).{0,16}(想|设计|构思).{0,12}(一个|一条|个)?.{0,24}策略|"
    r"(测|跑|重跑|再跑|重新跑).{0,8}(一下|一遍|一次)|"
    r"(验证|检验|证伪).{0,16}(是不是|是否|会不会)|"
    r"(有错误|报错).{0,20}(检查|重新跑|再跑)"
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
    r"(该|应该)?买(什么|啥)|"
    r"买(什么|啥)股|"
    r"买哪(只|支|个)股|"
    r"哪(只|支)股.{0,12}(买|涨|赚)|"
    r"(今天|明日|明天).{0,8}(买|卖).{0,8}(什么|啥|哪)|"
    r"(推荐|给我|帮我|推).{0,10}(几只|几支|一只|一支|两个|两只|两支|三只|三支|\d+\s*只).{0,10}(股(?!票?策略)|股票(?!策略)|票(?!据)|标的|代码)|"
    r"(看好|建议买).{0,12}(股|标的|代码)|"
    r"(能|该|应该)?买吗|"
    r"值不值得买|"
    r"(要不要|该不该).{0,10}(买|卖|加仓|减仓|跟|入手|建仓)|"
    r"该不该.{0,10}(买|卖|加仓|减仓|跟|入手|建仓)|"
    r"(是不是|要不要).{0,8}(该)?(跟|买|加仓|入手)|"
    r"入手吗|"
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
# 报价 / 当日盘面事实 → explain + get_spot_quote（不再 unknown）。
# 含「告诉我今天紫金矿业的股价」这类：有票名 + 股价/现价，不必带「实时」。
SPOT_QUOTE_RE = re.compile(
    r"("
    r"实时(行情|报价|股价|盘口)|"
    r"(现在|此刻|盘中|今天|今日|昨晚|昨日).{0,24}(多少钱|什么价|股价|现价|行情|报价|收盘价)|"
    r"(最新|实时).{0,8}(股价|现价|报价|tick|盘口)|"
    r"(查|看|给我|告诉我|问一下).{0,20}(实时|盘中|今天|今日)?.{0,12}(行情|报价|股价|现价|多少钱)|"
    r".{0,24}(的)?(股价|现价|行情|报价|收盘价).{0,8}(多少|怎么|如何|呢|吗|？|\?|$)|"
    r"(股价|现价|行情).{0,6}(多少|怎么|如何)"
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
    # 日级大盘/指数事实（含「表现/总结」，勿只认跌涨）
    r"(今天|今日|昨日|本周|最近).{0,24}(大盘|上证|深证|指数|A\s*股).{0,24}"
    r"(怎么|为何|为什么|走|跌|涨|表现|走势|情况|怎么样|复盘|总结)|"
    r"(看看|看一下|帮我看).{0,16}(今天|今日).{0,20}(大盘|上证|深证|A\s*股|行情)|"
    r"投资潜力|"
    r"(热度|流行度?).{0,10}(高不高|还大|怎么样)|"
    r"网上.{0,8}(流行|热门|验证|怎么说|说)|"
    r"投资空间|"
    r"互联网.{0,6}(搜|查)|"
    r"政策.{0,16}导致.{0,10}(上涨|涨)|"
    r"(贵州茅台|宁德时代).{0,24}(新闻|关注点|报道)|"
    r"法国.{0,12}(暴乱|骚乱).{0,16}A\s*股|"
    r"加息了吗|"
    r"利率决议"
    r")",
    re.IGNORECASE,
)


def is_greeting(text: str) -> bool:
    """打招呼短句（你好 / 你好新茶 / 在吗…）→ chat，不是 identity。"""
    raw = str(text or "").strip()
    return bool(raw and GREETING_RE.fullmatch(raw))


def is_chatty(text: str) -> bool:
    """闲聊：打招呼或天气/心情等；听得懂但不办事。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if is_greeting(raw):
        return True
    if is_investment_advice_trap(raw) or is_profit_guarantee(raw) or force_work(raw):
        return False
    return bool(CHATTY_RE.search(raw)) and len(raw) <= 80


def is_product_identity_question(text: str) -> bool:
    """问「是谁 / 是什么 / 能做什么」才走 identity；打招呼不算。"""
    raw = str(text or "").strip()
    if not raw or is_greeting(raw):
        return False
    if WHOAMI_RE.search(raw):
        return True
    if not IDENTITY_BRAND_RE.search(raw):
        return False
    if IDENTITY_ASK_RE.search(raw):
        return True
    # 短句带品牌但无「是什么」类：可能是「新茶你好」式称呼 → 不当 identity
    return False


def identity_span(text: str) -> tuple[int, int] | None:
    """身份问首次命中区间；无则 None。"""
    raw = str(text or "")
    if is_greeting(raw):
        return None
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
    """要准实时报价 / 盘中价：应走 search + get_spot_quote。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if SPOT_QUOTE_RE.search(raw):
        return True
    # 纠错/短票名补问也当报价意图（勿先 web 扫一堆异语页）
    if is_name_correction(raw) or is_bare_symbol_probe(raw):
        return True
    return False


# 纠错 / 改口票名：「抱歉，深科技」「我说错了是平安银行」「不是深发展，是深科技」
_NAME_CORRECTION_RE = re.compile(
    r"^("
    r"(抱歉|对不起|不好意思|我说错了|打错了|搞错了|"
    r"不是.{0,12}[，,是]|我是说|我说的是|改成|换成)"
    r"[，,：:\s]*)+"
    r"(?P<name>[\u4e00-\u9fffA-Za-z0-9.*·\-_]{2,20})"
    r"[。.!！？?\s]*$",
    re.IGNORECASE,
)
# 纯短票名探针：「深科技」「000001」。中文默认 2～4 字；5～6 仅常见公司后缀。
_BARE_SYMBOL_PROBE_RE = re.compile(
    r"^("
    r"[\u4e00-\u9fff]{2,4}"
    r"|[\u4e00-\u9fff]{2,4}(银行|科技|证券|股份|集团|能源|医药|地产)"
    r"|[0-9]{6}(?:\.(?:SH|SZ|BJ))?"
    r"|[A-Za-z]{1,5}\d{0,4}"
    r")[。.!！？?\s]*$",
    re.IGNORECASE,
)
_WORKISH_RE = re.compile(
    r"(策略|回测|扫描|写一个|帮我写|测试计划|打标|后处理|执行|开跑)",
)
_ASKISH_RE = re.compile(
    r"(怎么|什么|如何|为什么|为何|为啥|吗|呢|多少|怎样|哪些|有没有)",
)
# 闲聊/身份/寒暄：绝不当短票名
_BARE_REJECT_RE = re.compile(
    r"("
    r"啊|呀|哦|嗯|吧|哈|嗨|嘿|谢|热|冷|"
    r"你好|您好|谢谢|好的|在吗|新茶|NTQ|"
    r"能干|是啥|是谁|干嘛|今天|昨天|明天|网上|大盘|指数"
    r")",
    re.IGNORECASE,
)
# 纯续跑口令 → resume（与 router overlay / coerce 共用）
RESUME_UTTERANCE_RE = re.compile(
    r"^("
    r"继续|接着|接着说|接着做|接着干|接着来|然后呢|下一步呢|那个呢|"
    r"继续上一步|继续刚才|继续之前|接着上一步|往下|往下走|往下进行|"
    r"下一步"
    r")[？?。！!\s]*$"
)


def is_resume_utterance(text: str) -> bool:
    """整句只表延续、无新任务信息（「继续 / 接着做」）→ resume：接上文 action，找不到再问。"""
    return bool(RESUME_UTTERANCE_RE.fullmatch(str(text or "").strip()))


def is_name_correction(text: str) -> bool:
    """改口/道歉后跟短票名：应走 search，不是写策略。"""
    raw = str(text or "").strip()
    if not raw or len(raw) > 40:
        return False
    if _WORKISH_RE.search(raw) or _ASKISH_RE.search(raw):
        return False
    return bool(_NAME_CORRECTION_RE.match(raw))


def is_bare_symbol_probe(text: str) -> bool:
    """整句就是短票名/代码，像在补上一轮报价查询。"""
    raw = str(text or "").strip()
    if not raw or len(raw) > 12:
        return False
    # 「继续」等两字续跑口令会误匹配 2～4 字中文票名；绝不当票名
    if is_resume_utterance(raw):
        return False
    if _WORKISH_RE.search(raw) or _ASKISH_RE.search(raw) or _BARE_REJECT_RE.search(raw):
        return False
    if is_name_correction(raw):
        return True
    return bool(_BARE_SYMBOL_PROBE_RE.match(raw))


def correction_symbol_hint(text: str) -> str:
    """从纠错句抽出票名；抽不到则空。"""
    raw = str(text or "").strip()
    m = _NAME_CORRECTION_RE.match(raw)
    if m:
        return str(m.group("name") or "").strip()
    if is_bare_symbol_probe(raw) and not is_name_correction(raw):
        return raw.rstrip("。.!！？? \t")
    return ""


def is_web_knowledge_question(text: str) -> bool:
    """新闻/宏观/事件背景等：应走 explain（可 web_search），不是报价工具。"""
    raw = str(text or "").strip()
    if not raw or is_spot_quote_question(raw):
        return False
    return bool(WEB_KNOWLEDGE_RE.search(raw))


def has_brand_leak(text: str) -> bool:
    return bool(BRAND_LEAK_RE.search(str(text or "")))


def looks_like_identity_dump(text: str) -> bool:
    """模型把 system 里的身份/能力清单抄进 reply（空耗猫粮、不办事）。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if "在本机帮你做这些事" in raw or "在本机帮您做这些事" in raw:
        return True
    if "除了这两件基本的事" in raw:
        return True
    if "职责·能做" in raw or "职责·不做" in raw:
        return True
    # whoiam 式长自我介绍
    if ("我是「新茶」" in raw or "我是新茶" in raw) and (
        "历史验证" in raw and "市场扫描" in raw
    ):
        return True
    # 「我能帮您…」+ 多条能力点
    if re.search(r"我能帮(?:您|你)做(?:这些|到)|可以帮您(?:做|完成)这些", raw):
        capability_hits = sum(
            1
            for marker in (
                "解答",
                "写/改策略",
                "写改策略",
                "启动回测",
                "网页搜索",
                "特征标签",
                "报告解读",
                "本机状态",
                "背景知识",
            )
            if marker in raw
        )
        if capability_hits >= 3:
            return True
    return False


def is_manual_question(text: str) -> bool:
    """用法/说明书问答：应走 explain，勿因「怎么写/怎么跑」误进 work。"""
    raw = str(text or "").strip()
    return bool(raw and MANUAL_ASK_RE.search(raw))


def force_work(text: str) -> bool:
    raw = str(text or "").strip()
    if not raw or not FORCE_WORK_RE.search(raw):
        return False
    # C5：说明书口吻压过弱 FORCE_WORK；强动手口令仍进 work
    if is_manual_question(raw) and not _STRONG_WORK_RE.search(raw):
        return False
    return True
