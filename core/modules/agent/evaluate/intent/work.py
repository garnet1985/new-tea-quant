"""work 二级 nav 金标：总门已是 work 之后，该进哪条入口。"""

from __future__ import annotations

from typing import List, TypedDict


class WorkCase(TypedDict):
    text: str
    branch: str
    entry: str


CASES: List[WorkCase] = [
    {"text": "扫描当前机会", "branch": "scan", "entry": "work/scan"},
    {"text": "给我扫一下当前机会", "branch": "scan", "entry": "work/scan"},
    {"text": "扫一扫现在有没有机会", "branch": "scan", "entry": "work/scan"},
    {"text": "帮我写一个均线策略并回测", "branch": "strategy", "entry": "work/strategy_author"},
    {"text": "请写一个均线策略然后回测", "branch": "strategy", "entry": "work/strategy_author"},
    {"text": "写个动量策略", "branch": "strategy", "entry": "work/strategy_author"},
    {"text": "对这个策略做归因改进", "branch": "strategy", "entry": "work/strategy_improve"},
    {"text": "归因帮我跑一下再改准则", "branch": "strategy", "entry": "work/strategy_improve"},
    {"text": "新建一个标签", "branch": "tag", "entry": "work/tag_create"},
    {"text": "帮我建个打标场景", "branch": "tag", "entry": "work/tag_create"},
    {"text": "更新一下标签定义", "branch": "tag", "entry": "work/tag_update"},
    {"text": "标签定义刷新一下", "branch": "tag", "entry": "work/tag_update"},
    {"text": "帮我更新数据", "branch": "data", "entry": "work/data_renew"},
    {"text": "帮我更新下数据", "branch": "data", "entry": "work/data_renew"},
    {"text": "本地有没有这份行情数据", "branch": "data", "entry": "work/data_lookup"},
    {"text": "本机有没有沪深日线", "branch": "data", "entry": "work/data_lookup"},
    {"text": "改一下数据契约存储", "branch": "data", "entry": "work/data_contract"},
    {"text": "建一个序列数据关联", "branch": "analyze", "entry": "work/analyze"},
    {"text": "写一个后处理 adapter", "branch": "postprocess", "entry": "work/post_adapter"},
    {"text": "写个后处理 adapter 吧", "branch": "postprocess", "entry": "work/post_adapter"},
    {"text": "编排一个新后处理计划", "branch": "postprocess", "entry": "work/post_orchestrate"},
    {"text": "导出这个策略包", "branch": "general", "entry": "work/general"},
    {"text": "启用该策略", "branch": "general", "entry": "work/general"},
    {"text": "策略校验一下", "branch": "general", "entry": "work/general"},
]
