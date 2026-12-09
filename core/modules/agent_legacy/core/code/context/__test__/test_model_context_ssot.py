"""模型 context 窗口 SSOT → 投影预算。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.conf import conf
from core.modules.agent_legacy.core.code.context import projection_pack as pack


def test_model_windows_and_derived_budgets() -> None:
    assert conf.MODEL_CONTEXT_WINDOW_TOKENS["glm-4-flash"] == 128_000
    assert conf.MODEL_CONTEXT_WINDOW_TOKENS["deepseek-flash"] == 1_048_576
    assert conf.PROJECTION_BUDGET_NARROW_CHARS == conf.projection_budget_chars_for_model(
        conf.LANE_NARROW_MODEL_ID, fraction=conf.PROJECTION_WINDOW_FRACTION_NARROW
    )
    assert conf.PROJECTION_BUDGET_WIDE_CHARS == conf.projection_budget_chars_for_model(
        conf.LANE_WIDE_MODEL_ID, fraction=conf.PROJECTION_WINDOW_FRACTION_WIDE
    )
    assert pack.lane_budget_chars(pack.LANE_WIDE) > pack.lane_budget_chars(
        pack.LANE_NARROW
    )
