"""知识命中用例集：用「真实用户口语问法」测 search_wiki 能不能捞到对的那一篇。

与 ``knowledge.retrieval`` 的区别（很重要）
- ``retrieval`` 的 query 是照着文档措辞写的（含空格/术语），会高估召回；
- 本集刻意用口语、不带术语、不带空格，专门暴露「中文整句分词失效」这类缺陷。

期望按**文件名**匹配（``expect_files``），不绑目录：知识库目录重构过
（``know_how/`` → ``wiki/strategy/``、``wiki/ops/``），绑目录会逐个误报。

``variant``
- ``colloquial`` 口语问法（主战场）
- ``exact``      文档口径问法（对照组）
- ``negative``   wiki 里没有该主题（应零命中；只统计误报）

用法::

    python -m core.modules.agent.evaluate.knowledge.colloquial
    python -m core.modules.agent.evaluate.knowledge.colloquial --variant colloquial --show-hits
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, NotRequired, Optional, Sequence, TypedDict


class KnowledgeCase(TypedDict):
    id: str
    query: str
    """命中其中任一文件（按 basename 匹配）即算对。``None`` = 不该命中。"""
    expect_files: Optional[List[str]]
    """Top-5 命中正文里出现任一关键词，算「有可读内容」。"""
    expect_facts: NotRequired[List[str]]
    variant: str
    note: str


KNOWLEDGE_CASES: List[KnowledgeCase] = [
    # ============ colloquial：真实口语问法（当前主要问题所在） ============
    {
        "id": "K01",
        "query": "为什么我的策略不触发",
        "expect_files": ["write_strategy.md", "strategy_hooks.md"],
        "expect_facts": ["钩子", "触发", "is_opportunity"],
        "variant": "colloquial",
        "note": "用户不会说「策略钩子」，只会说「不触发」",
    },
    {
        "id": "K02",
        "query": "我的策略为什么没有交易信号",
        "expect_files": ["strategy_hooks.md", "write_strategy.md"],
        "expect_facts": ["钩子", "信号", "机会判定"],
        "variant": "colloquial",
        "note": "「交易信号」是口语，文档写「钩子/机会判定」",
    },
    {
        "id": "K03",
        "query": "策略不生效",
        "expect_files": ["effective_settings_fingerprint.md", "config_strategy_settings.md"],
        "expect_facts": ["生效", "指纹", "settings"],
        "variant": "colloquial",
        "note": "极短口语；没有术语锚点",
    },
    {
        "id": "K04",
        "query": "账户回撤很大怎么办",
        "expect_files": ["strategy_portfolio.md", "read_backtest_report.md"],
        "expect_facts": ["回撤"],
        "variant": "colloquial",
        "note": "产品口径：账户回撤看资金层/报告（canonical how_sharpe 短卡含 Calmar/最大回撤）；原期望 overview/philosophy 只是语料现状",
    },
    {
        "id": "K05",
        "query": "回测和实盘不一样",
        "expect_files": ["read_backtest_report.md", "backtest_engine.md"],
        "expect_facts": ["回测", "实盘"],
        "variant": "colloquial",
        "note": "典型困惑句，无问号无术语",
    },
    {
        "id": "K06",
        "query": "手续费在哪配置",
        "expect_files": ["config_strategy_settings.md"],
        "expect_facts": ["手续费", "费率", "fee"],
        "variant": "colloquial",
        "note": "「在哪配置」是位置问法",
    },
    {
        "id": "K07",
        "query": "我在哪里改策略参数",
        "expect_files": ["config_strategy_settings.md"],
        "expect_facts": ["参数", "settings", "配置"],
        "variant": "colloquial",
        "note": "位置问法 + 口语",
    },
    {
        "id": "K08",
        "query": "怎么设置止盈止损",
        "expect_files": ["config_strategy_settings.md", "goal_management.md"],
        "expect_facts": ["止盈止损", "止损"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K09",
        "query": "机会数为0怎么排查",
        "expect_files": ["strategy_enumerate.md", "adapter.md"],
        "expect_facts": ["机会"],
        "variant": "colloquial",
        "note": "产品口径：机会数为 0 → 机会盘点/钩子排查为主，adapter 为扫描后续语境（原期望仅 alias 绑定）",
    },
    {
        "id": "K10",
        "query": "数据库文件被锁住了",
        "expect_files": ["fix_duckdb_lock.md", "switch_database.md"],
        "expect_facts": ["锁", "duckdb"],
        "variant": "colloquial",
        "note": "报错式口语",
    },
    {
        "id": "K11",
        "query": "怎么切换数据库",
        "expect_files": ["switch_database.md"],
        "expect_facts": ["数据库", "切换"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K12",
        "query": "AI 密钥在哪配",
        "expect_files": ["configure_ai_key.md"],
        "expect_facts": ["密钥", "key"],
        "variant": "colloquial",
        "note": "中英混排口语",
    },
    {
        "id": "K13",
        "query": "数据基建怎么设计的",
        "expect_files": ["data_infrastructure.md"],
        "expect_facts": ["数据"],
        "variant": "colloquial",
        "note": "问设计动机",
    },
    {
        "id": "K14",
        "query": "路径命名有什么约定",
        "expect_files": ["conventions.md"],
        "expect_facts": ["命名", "约定"],
        "variant": "colloquial",
        "note": "无术语锚点，纯语义",
    },
    {
        "id": "K15",
        "query": "策略钩子是什么",
        "expect_files": ["strategy_hooks.md"],
        "expect_facts": ["钩子"],
        "variant": "colloquial",
        "note": "术语问法，作为 K01/K02 的对照",
    },
    {
        "id": "K16",
        "query": "怎么创建标签",
        "expect_files": ["create_tag.md", "tag.md"],
        "expect_facts": ["标签"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K17",
        "query": "版本怎么管理",
        "expect_files": ["manage_versions.md"],
        "expect_facts": ["版本"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K18",
        "query": "决策者模式怎么用",
        "expect_files": ["decision_maker.md"],
        "expect_facts": ["决策"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K19",
        "query": "怎么安装NTQ",
        "expect_files": ["install_ntq.md"],
        "expect_facts": ["安装"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K20",
        "query": "复权是怎么处理的",
        "expect_files": ["price_adjustment.md"],
        "expect_facts": ["复权"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K21",
        "query": "指标怎么用",
        "expect_files": ["indicators.md"],
        "expect_facts": ["指标"],
        "variant": "colloquial",
        "note": "",
    },
    {
        "id": "K22",
        "query": "K线数据缺失",
        "expect_files": ["data_infrastructure.md"],
        "expect_facts": ["数据"],
        "variant": "colloquial",
        "note": "语料缺口：无「K线」词条；行情数据主题归 data_infrastructure，补语料后可改期望",
    },
    # ============ exact：文档口径（对照组） ============
    {
        "id": "E01",
        "query": "夏普怎么算",
        "expect_files": ["read_backtest_report.md", "strategy_portfolio.md"],
        "expect_facts": ["夏普", "sharpe"],
        "variant": "exact",
        "note": "带术语，分词可用；用来和口语问法对比差距来源",
    },
    {
        "id": "E02",
        "query": "止损 stages 怎么写",
        "expect_files": ["config_strategy_settings.md"],
        "expect_facts": ["止损", "stages"],
        "variant": "exact",
        "note": "带空格与字段名，分词可用",
    },
    {
        "id": "E03",
        "query": "策略 settings 怎么配",
        "expect_files": ["config_strategy_settings.md"],
        "expect_facts": ["settings"],
        "variant": "exact",
        "note": "",
    },
    {
        "id": "E04",
        "query": "怎么读回测报告",
        "expect_files": ["read_backtest_report.md"],
        "expect_facts": ["报告"],
        "variant": "exact",
        "note": "",
    },
    {
        "id": "E05",
        "query": "stock_list_filter",
        "expect_files": ["config_strategy_settings.md"],
        "expect_facts": ["stock_list_filter"],
        "variant": "exact",
        "note": "精确标识符，关键词检索本应最强",
    },
    # ============ negative：wiki 里没有该主题 ============
    {
        "id": "N01",
        "query": "帮我订一张去上海的机票",
        "expect_files": None,
        "variant": "negative",
        "note": "完全无关，应为零命中",
    },
    {
        "id": "N02",
        "query": "今天北京天气怎么样",
        "expect_files": None,
        "variant": "negative",
        "note": "通用事实，不该由 wiki 命中",
    },
    {
        "id": "N03",
        "query": "怎么编译安卓内核",
        "expect_files": None,
        "variant": "negative",
        "note": "技术问题但不在产品域",
    },
]


@dataclass
class Metrics:
    total: int = 0
    zero_hit: int = 0
    doc_relevant: int = 0
    doc_at_k: Dict[int, int] = field(default_factory=dict)
    fact_checked: int = 0
    fact_hit: int = 0
    false_positive: int = 0
    zero_queries: List[str] = field(default_factory=list)
    misses: List[str] = field(default_factory=list)


def _hits(query: str) -> List[Dict[str, Any]]:
    from core.modules.agent.core.tools.general.wiki_search_tool import search_wiki

    out = search_wiki({"query": query})
    if not isinstance(out, dict) or not out.get("ok"):
        return []
    return list(out.get("hits") or [])


def _match(path: str, names: Sequence[str]) -> bool:
    """按文件名匹配，不绑目录（知识库目录重构过）。"""
    base = str(path or "").replace("\\", "/").rsplit("/", 1)[-1]
    return base in set(names)


def evaluate(
    cases: Sequence[KnowledgeCase],
    *,
    ks: Sequence[int] = (1, 3, 5),
) -> Dict[str, Metrics]:
    buckets: Dict[str, Metrics] = {"overall": Metrics()}
    for case in cases:
        variant = str(case.get("variant") or "unknown")
        m = buckets.setdefault(variant, Metrics())
        for target in (buckets["overall"], m):
            target.total += 1

        hits = _hits(case["query"])
        paths = [str(h.get("path") or "") for h in hits if isinstance(h, dict)]

        if not hits:
            for target in (buckets["overall"], m):
                target.zero_hit += 1
                target.zero_queries.append(f"{case['id']} {case['query']}")

        expect = case.get("expect_files")
        if expect:
            for target in (buckets["overall"], m):
                target.doc_relevant += 1
            for k in ks:
                if any(_match(p, expect) for p in paths[:k]):
                    for target in (buckets["overall"], m):
                        target.doc_at_k[k] = target.doc_at_k.get(k, 0) + 1
            if not any(_match(p, expect) for p in paths[: max(ks)]):
                for target in (buckets["overall"], m):
                    top = ",".join(paths[:5]) or "(空)"
                    target.misses.append(
                        f"{case['id']} {case['query']} → 期望={expect} 实际={top}"
                    )

        facts = case.get("expect_facts") or []
        if facts:
            for target in (buckets["overall"], m):
                target.fact_checked += 1
            blob = " ".join(str(h.get("text") or "") for h in hits[:5]).lower()
            if any(str(f).lower() in blob for f in facts):
                for target in (buckets["overall"], m):
                    target.fact_hit += 1

        if variant == "negative" and hits:
            for target in (buckets["overall"], m):
                target.false_positive += 1

    return buckets


def _rate(hit: int, rel: int) -> str:
    return f"{hit / rel:.0%}" if rel else "—"


def _fmt(name: str, m: Metrics, ks: Sequence[int]) -> str:
    parts = [
        f"[{name}] n={m.total}",
        f"零命中={m.zero_hit}/{m.total}({_rate(m.zero_hit, m.total)})",
    ]
    if m.doc_relevant:
        rec = " ".join(
            f"R@{k}={_rate(m.doc_at_k.get(k, 0), m.doc_relevant)}" for k in ks
        )
        parts.append(f"文档命中({m.doc_relevant}): {rec}")
    if m.fact_checked:
        parts.append(f"正文可读={_rate(m.fact_hit, m.fact_checked)}")
    if name == "negative":
        parts.append(f"误报={m.false_positive}/{m.total}")
    return " | ".join(parts)


def run_suite(
    *,
    variant: str = "",
    show_hits: bool = False,
    ks: Sequence[int] = (1, 3, 5),
) -> int:
    cases = [
        c for c in KNOWLEDGE_CASES if not variant or c.get("variant") == variant
    ]
    if not cases:
        print("无匹配用例", file=sys.stderr)
        return 2

    buckets = evaluate(cases, ks=ks)

    print("== 知识命中评测（口语 vs 文档口径） ==")
    for name in ("overall", "colloquial", "exact", "negative"):
        if name in buckets:
            print(_fmt(name, buckets[name], ks))

    overall = buckets["overall"]
    if overall.zero_queries:
        print(f"\n-- 零命中（{len(overall.zero_queries)} 条，模型拿不到任何证据）--")
        for row in overall.zero_queries:
            print(f"  {row}")

    if overall.misses:
        print(f"\n-- Top{max(ks)} 未命中期望文档（{len(overall.misses)} 条）--")
        for row in overall.misses[:20]:
            print(f"  {row}")

    if show_hits:
        print("\n-- 逐条明细 --")
        for case in cases:
            hits = _hits(case["query"])
            top = " | ".join(
                f"{h.get('path')}#{h.get('heading')}" for h in hits[:3]
            ) or "(空)"
            print(f"  {case['id']} {case['query']!r} → {len(hits)} 条: {top}")

    return 0


def run_select_suite(
    cases: Sequence[KnowledgeCase],
    *,
    provider_id: str,
    ks: Sequence[int] = (1, 2, 3),
) -> int:
    """LLM 目录选卡 vs 词面基线并排（A/B 证据；需真 Provider）。

    复刻生产 dispatch：词面精确子串（score ≥ 100）短路 → 记「词面直答」，
    不调模型——否则 A/B 会系统性低估选卡（E05 型误记）。
    """
    from core.modules.agent.core.intents.explain.doc_select import select_documents
    from core.modules.agent.core.tools.general.knowledge_search_tool import wiki_catalog

    catalog = wiki_catalog()
    picked_any_hit = 0
    picked_hits_at = {k: 0 for k in ks}
    lexical_hits_at = {k: 0 for k in ks}
    relevant = 0
    short_circuited = 0
    short_circuited_hit = 0
    rows = []
    for case in cases:
        expect = case.get("expect_files")
        if not expect:
            continue
        relevant += 1
        expect_set = set(expect)
        lexical_hits = _hits(case["query"])
        lexical_all = [str(h.get("path") or "") for h in lexical_hits]
        lexical_exact = any(
            (h.get("score") or 0) >= 100 for h in lexical_hits
        )
        # 词面 L@K 基线（全量统计）
        for k in ks:
            if any(str(p).rsplit("/", 1)[-1] in expect_set for p in lexical_all[:k]):
                lexical_hits_at[k] += 1
        if lexical_exact:
            # 生产 dispatch：词面精确命中，短路不调模型；
            # 命中判定按合成窗口口径（短路后词面只有前 6 条进窗）
            short_circuited += 1
            if any(
                str(p).rsplit("/", 1)[-1] in expect_set for p in lexical_all[:6]
            ):
                short_circuited_hit += 1
            continue
        picked = select_documents(
            case["query"], catalog, provider_id=provider_id
        )
        for k in ks:
            if any(
                str(p).rsplit("/", 1)[-1] in expect_set for p in picked[:k]
            ):
                picked_hits_at[k] += 1
        if any(str(p).rsplit("/", 1)[-1] in expect_set for p in picked):
            picked_any_hit += 1
        else:
            rows.append(
                f"  {case['id']} {case['query'][:36]!r} 选了 {picked or '(空)'} 期望 {expect}"
            )

    def rate(n: int, d: int) -> str:
        return f"{n / d:.0%}" if d else "—"

    sel_n = relevant - short_circuited
    sel = " ".join(f"S@{k}={rate(picked_hits_at[k], sel_n)}" for k in ks)
    lex = " ".join(f"L@{k}={rate(lexical_hits_at[k], relevant)}" for k in ks)
    covered = short_circuited_hit + picked_any_hit
    print(
        f"== LLM 目录选卡 vs 词面基线（provider={provider_id}, n={relevant}）=="
    )
    print(
        f"  词面短路直答: {short_circuited} 条（命中期望 {short_circuited_hit}）"
    )
    print(f"  选卡（余 {sel_n} 条）: {sel}  (any={rate(picked_any_hit, sel_n)})")
    print(f"  词面基线: {lex}")
    print(f"  生产组合覆盖（短路命中 ∪ 选卡命中）: {rate(covered, relevant)}")
    if rows:
        print(f"\n-- 选卡未命中（{len(rows)} 条）--")
        for row in rows[:15]:
            print(row)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core.modules.agent.evaluate.knowledge.colloquial",
        description="知识命中用例集：口语问法 / 文档口径 / 负样本",
    )
    parser.add_argument(
        "--variant", default="", help="只跑某类：colloquial/exact/negative，默认全部"
    )
    parser.add_argument("--show-hits", action="store_true", help="打印逐条 Top-3 命中")
    parser.add_argument(
        "--select",
        action="store_true",
        help="跑 LLM 目录选卡 vs 词面基线并排（需真 Provider）",
    )
    parser.add_argument("--provider", default="ntq", help="select 模式 Provider id")
    args = parser.parse_args(argv)
    cases = [
        c for c in KNOWLEDGE_CASES if not args.variant or c.get("variant") == args.variant
    ]
    if args.select:
        if not cases:
            print("无匹配用例", file=sys.stderr)
            return 2
        return run_select_suite(cases, provider_id=str(args.provider or "ntq"))
    return run_suite(variant=str(args.variant or ""), show_hits=bool(args.show_hits))


if __name__ == "__main__":
    raise SystemExit(main())
