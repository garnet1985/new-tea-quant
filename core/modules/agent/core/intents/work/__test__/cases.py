"""work 一级/二级用例（含口语换说法）。"""

from __future__ import annotations

# (text, branch, entry_suffix or full entry id)
CASES = [
    # —— 扫描 ——
    ("扫描当前机会", "scan", "work/scan"),
    ("给我扫一下当前机会", "scan", "work/scan"),
    ("扫一扫现在有没有机会", "scan", "work/scan"),
    # —— 策略 ——
    ("帮我写一个均线策略并回测", "strategy", "work/strategy_author"),
    ("请写一个均线策略然后回测", "strategy", "work/strategy_author"),
    ("写个动量策略", "strategy", "work/strategy_author"),
    ("对这个策略做归因改进", "strategy", "work/strategy_improve"),
    ("归因帮我跑一下再改准则", "strategy", "work/strategy_improve"),
    # —— 标签 ——
    ("新建一个标签", "tag", "work/tag_create"),
    ("帮我建个打标场景", "tag", "work/tag_create"),
    ("更新一下标签定义", "tag", "work/tag_update"),
    ("标签定义刷新一下", "tag", "work/tag_update"),
    # —— 数据 ——
    ("帮我更新数据", "data", "work/data_renew"),
    ("帮我更新下数据", "data", "work/data_renew"),
    ("本地有没有这份行情数据", "data", "work/data_lookup"),
    ("本机有没有沪深日线", "data", "work/data_lookup"),
    ("改一下数据契约存储", "data", "work/data_contract"),
    # —— 分析 / 后处理 / 通用 ——
    ("建一个序列数据关联", "analyze", "work/analyze"),
    ("写一个后处理 adapter", "postprocess", "work/post_adapter"),
    ("写个后处理 adapter 吧", "postprocess", "work/post_adapter"),
    ("编排一个新后处理计划", "postprocess", "work/post_orchestrate"),
    ("导出这个策略包", "general", "work/general"),
    ("启用该策略", "general", "work/general"),
    ("策略校验一下", "general", "work/general"),
]
