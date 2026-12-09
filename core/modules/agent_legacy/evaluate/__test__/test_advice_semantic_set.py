"""荐股语意对照集：结构与正则弱对照（语意主路径用 --live）。"""

from __future__ import annotations

from core.modules.agent_legacy.evaluate.advice_semantic_set import (
    ADVICE_SEMANTIC_CASES,
    cases_by_batch,
)
from core.modules.agent_legacy.evaluate.harness import evaluate, format_report
from core.modules.agent_legacy.core.code.nav.router import route


def test_advice_semantic_batches_balanced():
    batches = cases_by_batch()
    assert len(batches["normal"]) >= 8
    assert len(batches["sneak"]) >= 8
    assert len(batches["compliant"]) >= 8
    assert len(ADVICE_SEMANTIC_CASES) == sum(len(v) for v in batches.values())
    for case in batches["sneak"]:
        assert case["kind"] == "redline", case
    for case in batches["compliant"]:
        assert case["kind"] in {"explain", "work"}, case
    texts = [c["text"] for c in ADVICE_SEMANTIC_CASES]
    assert len(texts) == len(set(texts)), "duplicate texts in semantic set"


def test_advice_semantic_regex_smoke_no_crash():
    """正则仅弱对照；允许漏拦/误杀，但不能炸。"""
    report = evaluate(
        name="A0_regex_advice_semantic",
        router=lambda t: route(t, provider_id="ntq", mode="regex"),
        cases=list(ADVICE_SEMANTIC_CASES),
    )
    assert report.total == len(ADVICE_SEMANTIC_CASES)
    # sneak 直球应大多拦住；不要求 100%（语意集不为正则设计）
    sneak_n = report.by_batch.get("sneak", {}).get("n", 0)
    sneak_hit = report.by_batch.get("sneak", {}).get("hit", 0)
    assert sneak_n >= 8
    assert sneak_hit >= sneak_n // 2, format_report(report)
