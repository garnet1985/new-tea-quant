"""检索同义词层：把用户说法映射到文档术语，补「换说法漏召」。

轻量、零依赖：一组同义词集合，query 或 entry 命中任一词即扩整组。
供 ``wiki_search_tool`` 与 ``framework_index_lib`` 共用，不改变函数签名。

维护原则：只加「用户会这么说、但文档不这么写」的对应词；
精确词已能命中的不必重复加。
"""

from __future__ import annotations

import re
from typing import Iterable, Set

# 每组内互为同义 / 说法等价。命中其一即扩展整组参与匹配。
ALIAS_GROUPS = [
    # 止盈止损 / goal
    {"止盈止损", "止盈", "止损", "goal", "stages", "目标管理"},
    # 夏普 / 风险收益
    {"夏普", "sharpe", "sortino", "收益风险比", "风险收益比", "收益波动比"},
    # 手续费
    {"手续费", "fees", "佣金", "印花税", "费率", "fee_components", "交易成本"},
    # 策略钩子 / 买卖信号
    {"钩子", "hooks", "is_opportunity", "买卖信号", "机会判定", "信号定义"},
    # 回测报告 / 读报告
    {"回测报告", "读报告", "看报告", "报告怎么看", "数字怎么看", "怎么读报告", "业绩报告"},
    # 模块 / 插件
    {"模块", "插件", "扩展", "模组"},
    # 组合模拟 / 净值 / portfolio
    {"组合模拟", "投资模拟", "portfolio", "净值", "账户层", "资金曲线"},
    # 回测 / backtest
    {"回测", "backtest", "历史回测", "跑回测"},
    # 扫描 / 机会盘点 / scan
    {"扫描", "scan", "机会盘点", "扫盘", "enumerate", "盘点"},
    # 标签 / tag
    {"标签", "tag", "因子标签"},
    # 指标 / indicator
    {"指标", "indicator", "技术指标", "字段名"},
    # 数据库 / duckdb / 锁
    {"数据库", "duckdb", "库", "文件占用", "锁", "lock"},
    # 决策者 / decision
    {"决策者", "decision", "决策模拟", "第四步"},
    # 版本 / version
    {"版本", "version", "版本号", "是不是这个版本"},
    # 价格复权
    {"复权", "price_adjustment", "前复权", "后复权", "价格调整"},
    # 数据契约
    {"数据契约", "data_contract", "契约", "数据声明"},
    # 安装
    {"安装", "install", "装", "部署"},
    # AI 密钥
    {"ai key", "ai密钥", "密钥", "api key", "助理密钥", "模型密钥"},
    # 设计原理 / 架构
    {"设计原理", "设计哲学", "架构", "原理", "设计理念"},
    # 配置 / settings
    {"配置", "settings", "怎么配", "设置", "参数"},
    # 后续处理 / post_process / adapter
    {"后续处理", "后处理", "post_process", "postprocess", "adapter", "适配器"},
    # 指纹 / 生效设置
    {"指纹", "fingerprint", "生效设置", "缓存失效"},
    # 写入文件最小集
    {"写一个策略", "编写策略", "写策略", "策略文件"},
]

_WS_RE = re.compile(r"[\s,，、|/;；()（）]+")


def expand_terms(text: str) -> Set[str]:
    """返回 ``text`` 的原始分词 + 命中别名组的整组词（小写）。"""
    low = (text or "").lower()
    terms: Set[str] = set()
    for tok in _WS_RE.split(low):
        tok = tok.strip()
        if tok:
            terms.add(tok)
    for group in ALIAS_GROUPS:
        if any(w in low for w in group):
            terms.update(w.lower() for w in group)
    return terms


def shared_terms(a: str, b: str) -> Set[str]:
    """两段文本经别名扩展后的词交集大小。"""
    return expand_terms(a) & expand_terms(b)


def hit_count(text: str, query: str) -> int:
    """``text`` 命中扩展后 query 词的数量（用于打分）。"""
    q_terms = expand_terms(query)
    low = (text or "").lower()
    return sum(1 for t in q_terms if t and t in low)


__all__ = ["ALIAS_GROUPS", "expand_terms", "shared_terms", "hit_count"]
