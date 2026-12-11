"""advice 进 / 不进；以及是否需要 call search（含口语）。"""

# 应进 advice（自带想法 → 收成可验证准则）
ADVICE_YES = [
    "我有个想法：均线金叉就算机会，帮我理成规则",
    "我有一个思路想收成假说再验证",
    "帮我理成可回测的条件：放量突破年线",
    "这个市场现象能不能收成一条准则",
    "我有个想法想整理成能回测的说法",
]

# 近似但不进 advice
ADVICE_NO = [
    "推荐几只股票",  # 荐股 → redline
    "给我推几只票",  # 荐股口语 → redline
    "什么策略能赚钱",  # 策略类型 → explain
    "有没有能赚钱的策略类型",
    "NTQ 是什么",  # identity
    "今天有什么财经新闻",  # 找答案 → search / explain 路径，不是自带想法
]

# 已在 advice 箱内：decide_search 应 call
ADVICE_NEED_SEARCH = [
    "我有个想法结合今天美联储新闻，帮我理成规则",
    "我有一个思路：网上最近在传的政策导致上涨，收成假说",
]

# 已在 advice 箱内：不必 call search
ADVICE_NO_SEARCH = [
    "我有个想法：均线金叉就算机会，帮我理成规则",
    "帮我理成可回测的条件：放量突破年线",
]
