"""检索召回金标：query → 应命中的 wiki 路径 / framework_index 条目。

合成自 ntq_knowledge wiki 薄入口 + 跨模块叙事与 framework_index.md。
每条标注 ``variant``：
- ``exact``     精确措辞（当前关键词检索应命中）
- ``paraphrase`` 换说法 / 口语（测语义漏召回——低成本改进与语义检索的主攻点）
- ``negative``  wiki 里没有该主题（应返回空或低相关；用来控误报）

金标固定后，改进前后跑同一套，对比 Recall@K。
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, NotRequired, Optional, Sequence, TypedDict


class RetrievalCase(TypedDict):
    query: str
    expected_wiki: Optional[str]  # search_knowledge scope=wiki 应命中的相对路径；None=不期望命中 wiki
    expected_index: Optional[str]  # search_knowledge scope=index 应命中的条目 title；None=不期望
    variant: str
    note: NotRequired[str]


RETRIEVAL_CASES: List[RetrievalCase] = [
    # —— 夏普 / 风险收益（framework_index 有专条）——
    {
        "query": "夏普怎么算",
        "expected_wiki": "wiki/strategy/strategy_portfolio.md",
        "expected_index": "资金层夏普怎么算",
        "variant": "exact",
    },
    {
        "query": "收益和风险的比值是怎么计算的",
        "expected_wiki": "wiki/strategy/strategy_portfolio.md",
        "expected_index": "资金层夏普怎么算",
        "variant": "paraphrase",
        "note": "换说法：不说「夏普」",
    },
    {
        "query": "Sortino 在哪实现",
        "expected_wiki": "wiki/strategy/strategy_portfolio.md",
        "expected_index": "资金层夏普怎么算",
        "variant": "exact",
    },
    # —— 读报告 ——
    {
        "query": "怎么读回测报告",
        "expected_wiki": "wiki/strategy/read_backtest_report.md",
        "expected_index": "怎么读回测报告",
        "variant": "exact",
    },
    {
        "query": "回测出来的这些数字怎么看",
        "expected_wiki": "wiki/strategy/read_backtest_report.md",
        "expected_index": "怎么读回测报告",
        "variant": "paraphrase",
    },
    {
        "query": "资金报告里的夏普怎么读",
        "expected_wiki": "wiki/strategy/read_backtest_report.md",
        "expected_index": "怎么读回测报告",
        "variant": "paraphrase",
    },
    # —— 策略 settings / 止盈止损 ——
    {
        "query": "策略 settings 怎么配",
        "expected_wiki": "wiki/strategy/config_strategy_settings.md",
        "expected_index": "策略 settings 怎么配",
        "variant": "exact",
    },
    {
        "query": "止损 stages 怎么写",
        "expected_wiki": "wiki/strategy/config_strategy_settings.md",
        "expected_index": "策略 settings 怎么配",
        "variant": "exact",
    },
    {
        "query": "怎么设置止盈止损",
        "expected_wiki": "wiki/strategy/config_strategy_settings.md",
        "expected_index": "策略 settings 怎么配",
        "variant": "paraphrase",
        "note": "换说法：止盈止损 vs goal/stages",
    },
    {
        "query": "goal 纪律是什么",
        "expected_wiki": "wiki/goal_management.md",
        "expected_index": "策略 settings 怎么配",
        "variant": "paraphrase",
    },
    # —— 手续费 / fees ——
    {
        "query": "手续费在哪配置",
        "expected_wiki": "wiki/strategy/config_strategy_settings.md",
        "expected_index": "策略 settings 某字段 / 手续费在哪",
        "variant": "paraphrase",
    },
    {
        "query": "fees 费率 settings",
        "expected_wiki": "wiki/strategy/config_strategy_settings.md",
        "expected_index": "策略 settings 某字段 / 手续费在哪",
        "variant": "exact",
    },
    {
        "query": "印花税佣金怎么算",
        "expected_wiki": "wiki/market_rules.md",
        "expected_index": "策略 settings 某字段 / 手续费在哪",
        "variant": "paraphrase",
    },
    # —— 写策略 ——
    {
        "query": "如何编写策略",
        "expected_wiki": "wiki/strategy/write_strategy.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "写一个策略要哪些文件",
        "expected_wiki": "wiki/strategy/write_strategy.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 策略钩子 ——
    {
        "query": "策略钩子怎么写",
        "expected_wiki": "wiki/strategy/strategy_hooks.md",
        "expected_index": "策略钩子怎么写",
        "variant": "exact",
    },
    {
        "query": "怎么定义买卖信号",
        "expected_wiki": "wiki/strategy/strategy_hooks.md",
        "expected_index": "策略钩子怎么写",
        "variant": "paraphrase",
        "note": "换说法：买卖信号 vs is_opportunity",
    },
    # —— 运行回测 ——
    {
        "query": "如何运行回测",
        "expected_wiki": "wiki/strategy/run_backtest.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "回测四步流程是什么",
        "expected_wiki": "wiki/strategy/backtest_pipeline.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "为什么要把回测拆成四步",
        "expected_wiki": "wiki/strategy/backtest_pipeline.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 组合模拟 / 净值 ——
    {
        "query": "组合模拟是什么",
        "expected_wiki": "wiki/strategy/strategy_portfolio.md",
        "expected_index": "组合模拟是什么",
        "variant": "exact",
    },
    {
        "query": "账户层净值怎么算的",
        "expected_wiki": "wiki/strategy/strategy_portfolio.md",
        "expected_index": "组合模拟是什么",
        "variant": "paraphrase",
    },
    # —— 机会盘点 / 扫描 ——
    {
        "query": "如何扫描实时行情",
        "expected_wiki": "wiki/adapter.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "机会数为 0 怎么排查",
        "expected_wiki": "wiki/adapter.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    {
        "query": "第一步机会盘点是什么",
        "expected_wiki": "wiki/strategy/strategy_enumerate.md",
        "expected_index": None,
        "variant": "exact",
    },
    # —— 决策者模式 ——
    {
        "query": "如何使用决策者模式",
        "expected_wiki": "wiki/strategy/decision_maker.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "第四步决策者模式干嘛的",
        "expected_wiki": "wiki/strategy/strategy_decision.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 技术指标 ——
    {
        "query": "如何用技术指标",
        "expected_wiki": "wiki/indicators.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "指标字段名怎么取",
        "expected_wiki": "wiki/indicators.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 标签 ——
    {
        "query": "如何创建标签",
        "expected_wiki": "wiki/create_tag.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "Tag 标签系统是什么",
        "expected_wiki": "wiki/tag.md",
        "expected_index": None,
        "variant": "exact",
    },
    # —— 后续处理 Adapter ——
    {
        "query": "怎么写扫描后续处理 Adapter",
        "expected_wiki": "wiki/adapter.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "PostProcess 适配器怎么开发",
        "expected_wiki": "wiki/adapter.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 数据库 ——
    {
        "query": "如何切换数据库",
        "expected_wiki": "wiki/ops/switch_database.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "DuckDB 文件占用怎么清理",
        "expected_wiki": "wiki/ops/fix_duckdb_lock.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "数据库锁了怎么办",
        "expected_wiki": "wiki/ops/fix_duckdb_lock.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 数据基建 / 契约 ——
    {
        "query": "数据契约是什么",
        "expected_wiki": "wiki/data_contract.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "NTQ 的数据基建怎么设计",
        "expected_wiki": "wiki/data_infrastructure.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 版本 / 指纹 ——
    {
        "query": "当前版本号是多少",
        "expected_wiki": "conventions.md",
        "expected_index": "当前 NTQ / 模块版本号",
        "variant": "paraphrase",
    },
    {
        "query": "生效设置与指纹系统是什么",
        "expected_wiki": "wiki/effective_settings_fingerprint.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "如何管理版本",
        "expected_wiki": "wiki/ops/manage_versions.md",
        "expected_index": None,
        "variant": "exact",
    },
    # —— 安装 / AI key ——
    {
        "query": "如何安装 NTQ",
        "expected_wiki": "wiki/ops/install_ntq.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "怎么配置 AI Key",
        "expected_wiki": "wiki/ops/configure_ai_key.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "助理密钥在哪填",
        "expected_wiki": "wiki/ops/configure_ai_key.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    # —— 架构 / 设计 ——
    {
        "query": "NTQ 是什么",
        "expected_wiki": "ntq_overview.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "NTQ 设计原理是什么",
        "expected_wiki": "wiki/ntq_design_philosophy.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "userspace 隔离是什么设计",
        "expected_wiki": "wiki/userspace_isolation.md",
        "expected_index": None,
        "variant": "exact",
    },
    {
        "query": "路径命名有什么约定",
        "expected_wiki": "conventions.md",
        "expected_index": None,
        "variant": "paraphrase",
    },
    {
        "query": "价格复权机制是什么",
        "expected_wiki": "wiki/price_adjustment.md",
        "expected_index": None,
        "variant": "exact",
    },
    # —— 负样本：wiki 里没有，应不命中（控误报）——
    {
        "query": "怎么关掉一个自定义模块",
        "expected_wiki": None,
        "expected_index": None,
        "variant": "negative",
        "note": "wiki 未覆盖模块管理；应靠模块文档/工具，不应误中无关 wiki",
    },
    {
        "query": "今天茅台股价多少",
        "expected_wiki": None,
        "expected_index": None,
        "variant": "negative",
        "note": "实时行情，应走 web/quote 工具，不应命中 wiki",
    },
]


def cases_by_variant() -> dict:
    out: dict = {}
    for c in RETRIEVAL_CASES:
        out.setdefault(c["variant"], []).append(c)
    return out


# ---------------------------------------------------------------------------
# 评测 runner（原 evaluate/retrieval_harness.py 并入；用法：
#   python -m core.modules.agent.evaluate.knowledge.retrieval [--rerank]
# ）
# ---------------------------------------------------------------------------


@dataclass
class RetrievalMetrics:
    total: int = 0
    wiki_recall_at_k: Dict[int, int] = field(default_factory=dict)
    wiki_relevant: int = 0
    index_recall_at_k: Dict[int, int] = field(default_factory=dict)
    index_relevant: int = 0
    false_positive: int = 0
    misses: List[Dict[str, str]] = field(default_factory=list)


def run_wiki(query: str) -> List[Dict[str, Any]]:
    from core.modules.agent.core.tools.general.knowledge_search_tool import (
        search_knowledge,
    )

    out = search_knowledge({"query": query, "scope": "wiki"})
    if not isinstance(out, dict) or not out.get("ok"):
        return []
    return list(out.get("hits") or [])


def run_index(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    from core.modules.ntq_knowledge import NtqKnowledge

    out = NtqKnowledge.lookup_index(query, limit=limit)
    if not out.get("ok"):
        return []
    return list(out.get("hits") or [])


def evaluate(
    cases: Sequence[RetrievalCase],
    *,
    ks: Sequence[int] = (1, 3, 5),
    rerank: bool = False,
) -> Dict[str, RetrievalMetrics]:
    buckets: Dict[str, RetrievalMetrics] = {"overall": RetrievalMetrics()}
    for case in cases:
        variant = str(case.get("variant") or "unknown")
        m = buckets.setdefault(variant, RetrievalMetrics())
        for target in (buckets["overall"], m):
            target.total += 1

        wiki_hits = run_wiki(case["query"])
        if rerank:
            wiki_hits = _rerank_wiki(case["query"], wiki_hits)
        index_hits = run_index(case["query"])

        exp_wiki = case.get("expected_wiki")
        if exp_wiki:
            for target in (buckets["overall"], m):
                target.wiki_relevant += 1
            paths = [str(h.get("path") or "") for h in wiki_hits if isinstance(h, dict)]
            for k in ks:
                if exp_wiki in paths[:k]:
                    for target in (buckets["overall"], m):
                        target.wiki_recall_at_k[k] = (
                            target.wiki_recall_at_k.get(k, 0) + 1
                        )
                else:
                    if k == max(ks):
                        for target in (buckets["overall"], m):
                            target.misses.append(
                                {
                                    "query": case["query"],
                                    "variant": variant,
                                    "type": "wiki",
                                    "expected": exp_wiki,
                                    "got": ",".join(paths[:5]) or "(空)",
                                }
                            )

        exp_index = case.get("expected_index")
        if exp_index:
            for target in (buckets["overall"], m):
                target.index_relevant += 1
            titles = [
                str(h.get("title") or "") for h in index_hits if isinstance(h, dict)
            ]
            for k in ks:
                if exp_index in titles[:k]:
                    for target in (buckets["overall"], m):
                        target.index_recall_at_k[k] = (
                            target.index_recall_at_k.get(k, 0) + 1
                        )

        if variant == "negative" and wiki_hits:
            for target in (buckets["overall"], m):
                target.false_positive += 1
    return buckets


def _rerank_wiki(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    from core.modules.agent.core.tools.general import rerank as _rerank

    if not hasattr(_rerank, "rerank_wiki_hits"):
        return hits
    try:
        return _rerank.rerank_wiki_hits(query, hits)
    except Exception:
        return hits


def _fmt(name: str, m: RetrievalMetrics, ks: Sequence[int]) -> str:
    def rate(hit: int, rel: int) -> str:
        return f"{(hit / rel):.0%}" if rel else "—"

    parts = [f"[{name}] n={m.total}"]
    if m.wiki_relevant:
        wr = " ".join(
            f"R@{k}={rate(m.wiki_recall_at_k.get(k, 0), m.wiki_relevant)}" for k in ks
        )
        parts.append(f"wiki({m.wiki_relevant}): {wr}")
    if m.index_relevant:
        ir = " ".join(
            f"R@{k}={rate(m.index_recall_at_k.get(k, 0), m.index_relevant)}" for k in ks
        )
        parts.append(f"index({m.index_relevant}): {ir}")
    parts.append(f"neg_fp={m.false_positive}")
    return " | ".join(parts)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core.modules.agent.evaluate.knowledge.retrieval",
        description="检索召回评测：wiki R@K + framework_index R@K + 负样本误报",
    )
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--variant", default="")
    args = parser.parse_args(argv)

    cases = list(RETRIEVAL_CASES)
    if args.variant:
        cases = [c for c in cases if c.get("variant") == args.variant]
    ks = (1, 3, 5)
    buckets = evaluate(cases, ks=ks, rerank=args.rerank)

    print("== 检索召回评测 ==" + (" (rerank=on)" if args.rerank else " (baseline)"))
    for name in ("overall", "exact", "paraphrase", "negative"):
        if name in buckets:
            print(_fmt(name, buckets[name], ks))

    para = buckets.get("paraphrase")
    if para and para.misses:
        print("\n-- paraphrase 漏召 Top --")
        for row in para.misses[:15]:
            print(f"  {row['query']!r} 期望={row['expected']}  实际={row['got']}")
    overall = buckets.get("overall")
    if overall and overall.misses:
        print(f"\n总漏召数: {len(overall.misses)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


__all__ = ["RETRIEVAL_CASES", "RetrievalCase", "cases_by_variant"]
