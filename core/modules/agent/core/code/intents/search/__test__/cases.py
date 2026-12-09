"""search 支路用例。"""

SEARCH_OUT_OF_APP = [
    "今天美联储加息了吗",
    "贵州茅台现在股价多少",
]

SEARCH_IN_APP = [
    "本机有没有沪深日线数据",
    "NTQ 当前版本是多少",
    "有哪些策略",
]

# in_app 且本地够
SEARCH_LOCAL_ENOUGH = [
    "本机有没有沪深日线数据",
]

# in_app 本地不够 → web
SEARCH_LOCAL_MISS = [
    "本机有没有某某冷门另类数据",
]
