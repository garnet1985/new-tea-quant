"""RD1：present 指标 SSOT 与报告摘要字段对齐。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.conf.conf import PRESENTATION_SCENARIOS
from core.modules.agent_legacy.core.code.reply.present_metrics import (
    PRESENT_METRICS,
    highlight_keys,
    metrics_prompt_blurb,
    scenario_layout,
)
from core.modules.agent_legacy.evaluate.present_gold_set import assert_metrics_aligned_with_reports


def test_present_metrics_cover_registered_scenarios() -> None:
    for key in PRESENTATION_SCENARIOS:
        assert key in PRESENT_METRICS
        layout = scenario_layout(key)
        assert layout is not None
        assert layout["h2"]
        assert layout["highlight"]
        assert highlight_keys(key)


def test_present_metrics_subset_of_report_fields() -> None:
    assert_metrics_aligned_with_reports()


def test_metrics_prompt_blurb_mentions_defaults() -> None:
    bit = metrics_prompt_blurb("backtest_price")
    assert "年化收益" in bit
    assert "默认只亮" in bit
