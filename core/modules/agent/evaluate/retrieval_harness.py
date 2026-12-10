"""检索召回评测：跑 search_wiki + lookup_framework_index，算 Recall@K。

与线上一致：直接调底层检索函数（search_wiki / load_local_entries + match_entries），
不触发远端会员通道、不记账。改进前后跑同一套 ``RETRIEVAL_CASES`` 对比。

用法::

    python -m core.modules.agent.evaluate.retrieval_harness            # 基线
    python -m core.modules.agent.evaluate.retrieval_harness --rerank   # 开启 rerank 后对比
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from core.modules.agent.core.code.tools.general.framework_index_lib import (
    load_local_entries,
    match_entries,
)
from core.modules.agent.core.code.tools.general.wiki_search_tool import search_wiki
from core.modules.agent.evaluate.retrieval_gold_set import RETRIEVAL_CASES, RetrievalCase


@dataclass
class RetrievalMetrics:
    total: int = 0
    wiki_recall_at_k: Dict[int, int] = field(default_factory=dict)
    wiki_relevant: int = 0
    index_recall_at_k: Dict[int, int] = field(default_factory=dict)
    index_relevant: int = 0
    false_positive: int = 0  # negative 却命中
    misses: List[Dict[str, str]] = field(default_factory=list)


def _wiki_hit_paths(hits: Sequence[Dict[str, Any]]) -> List[str]:
    return [str(h.get("path") or "") for h in hits if isinstance(h, dict)]


def _index_hit_titles(hits: Sequence[Dict[str, Any]]) -> List[str]:
    return [str(h.get("title") or "") for h in hits if isinstance(h, dict)]


def run_wiki(query: str) -> List[Dict[str, Any]]:
    out = search_wiki({"query": query})
    if not isinstance(out, dict) or not out.get("ok"):
        return []
    return list(out.get("hits") or [])


def run_index(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    entries = load_local_entries()
    if not entries:
        return []
    return match_entries(query, entries, limit=limit)


def evaluate(
    cases: Sequence[RetrievalCase],
    *,
    ks: Sequence[int] = (1, 3, 5),
    rerank: bool = False,
) -> Dict[str, RetrievalMetrics]:
    """返回 overall + 各 variant 的指标。"""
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
            paths = _wiki_hit_paths(wiki_hits)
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
            titles = _index_hit_titles(index_hits)
            for k in ks:
                if exp_index in titles[:k]:
                    for target in (buckets["overall"], m):
                        target.index_recall_at_k[k] = (
                            target.index_recall_at_k.get(k, 0) + 1
                        )

        if variant == "negative":
            # 负样本：命中了任意 wiki 即误报
            if wiki_hits:
                for target in (buckets["overall"], m):
                    target.false_positive += 1
    return buckets


def _rerank_wiki(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """B3 接入点：预留 rerank 后处理。未启用 rerank 模块时原样返回。"""
    try:
        from core.modules.agent.core.code.tools.general import rerank as _rerank
    except ImportError:
        return hits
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
        wr = " ".join(f"R@{k}={rate(m.wiki_recall_at_k.get(k, 0), m.wiki_relevant)}" for k in ks)
        parts.append(f"wiki({m.wiki_relevant}): {wr}")
    if m.index_relevant:
        ir = " ".join(
            f"R@{k}={rate(m.index_recall_at_k.get(k, 0), m.index_relevant)}" for k in ks
        )
        parts.append(f"index({m.index_relevant}): {ir}")
    parts.append(f"neg_fp={m.false_positive}")
    return " | ".join(parts)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rerank", action="store_true", help="启用 wiki rerank 后处理")
    parser.add_argument(
        "--variant",
        default="",
        help="只跑某 variant（exact/paraphrase/negative），默认全部",
    )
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

    # 漏召明细（paraphrase 最值得看）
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
