"""conf 可调常量存在且类型合理。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.conf import (
    PIPELINE_MAX_STEPS,
    PRESENT_CONCLUSION_MAX_CHARS,
    PRESENT_MAX_TOKENS,
    PRESENTATION_SCENARIOS,
    PRODUCT_PROVIDER_ID,
    READ_FILE_MAX_CHARS,
    TOOL_AWAIT_SECONDS,
    TOOL_RESULT_MSG_MAX_CHARS,
    WORKING_KEEP_TOOL_PAIRS,
    WORKER_TIMEOUT_SECONDS,
)


def test_conf_knobs() -> None:
    assert PRODUCT_PROVIDER_ID == "ntq"
    assert PIPELINE_MAX_STEPS >= 1
    assert WORKER_TIMEOUT_SECONDS > 0
    assert TOOL_AWAIT_SECONDS > WORKER_TIMEOUT_SECONDS


def test_catfood_c2_observation_caps() -> None:
    assert WORKING_KEEP_TOOL_PAIRS == 2
    assert TOOL_RESULT_MSG_MAX_CHARS <= 4000
    assert READ_FILE_MAX_CHARS <= 16_000


def test_catfood_c3_present_caps() -> None:
    assert PRESENT_MAX_TOKENS <= 2048
    assert PRESENT_CONCLUSION_MAX_CHARS <= 6000


def test_presentation_scenarios() -> None:
    assert "backtest_price" in PRESENTATION_SCENARIOS
    assert "backtest_enum" in PRESENTATION_SCENARIOS
    assert "backtest_portfolio" in PRESENTATION_SCENARIOS
    assert "backtest_scan" in PRESENTATION_SCENARIOS
    assert "backtest_attribution" in PRESENTATION_SCENARIOS
    assert PRESENTATION_SCENARIOS["backtest_price"].startswith("templates/")
    assert PRESENTATION_SCENARIOS["backtest_scan"].startswith("templates/")
    assert PRESENT_MAX_TOKENS >= 512
