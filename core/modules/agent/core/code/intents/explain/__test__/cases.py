"""explain 四支路用例。"""

# app 外 → call search → reply
EXPLAIN_EXTERNAL = [
    "今天美联储加息了吗",
    "贵州茅台现在股价多少",
]

# 概念/原理 → gather → reply（默认够）
EXPLAIN_CONCEPT = [
    "回测四步的原理是什么",
    "怎么配置策略 settings",
    "userspace 和 core 有什么区别",
]

# 概念不够 → call search（测时 wiki_enough=False）
EXPLAIN_CONCEPT_INSUFFICIENT = [
    "这个冷门指标在文档里怎么讲的",
]

# 报告 → gather → guided（wiki_hit=True）
EXPLAIN_REPORT_ENOUGH = [
    "帮我讲讲这份回测报告",
    "上次扫描报告里机会数是什么意思",
]

# 报告不够 → call search → guided
EXPLAIN_REPORT_NEED_SEARCH = [
    "报告里这笔回撤和昨天新闻有没有关系",
]

# 代码 → gather → reply
EXPLAIN_CODE = [
    "strategy_ops action=validate 的调用链怎么走",
    "帮我讲讲这段策略源码在做什么",
]

# 代码不够 → call search
EXPLAIN_CODE_INSUFFICIENT = [
    "这个内部 hook 在源码里怎么实现的",
]
