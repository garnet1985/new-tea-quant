"""回复服务：present 模版套用 + 多问收尾拼装。"""

from core.modules.agent.core.code.infra.present.finalize import (
    PRODUCT_DISCLAIMER,
    ensure_product_disclaimer,
    merge_queue_replies,
    present_outcome,
    scenario_wants_disclaimer,
    strip_product_disclaimer,
)
from core.modules.agent.core.code.infra.present.present import (
    known_scenarios,
    load_template,
    record_tool_seen,
    resolve_present_scenario,
    run_present,
    template_tool_note,
)
from core.modules.agent.core.code.infra.present.present_metrics import (
    PRESENT_METRICS,
    metrics_prompt_blurb,
    scenario_layout,
)

__all__ = [
    "PRESENT_METRICS",
    "PRODUCT_DISCLAIMER",
    "ensure_product_disclaimer",
    "known_scenarios",
    "load_template",
    "merge_queue_replies",
    "metrics_prompt_blurb",
    "present_outcome",
    "record_tool_seen",
    "resolve_present_scenario",
    "run_present",
    "scenario_layout",
    "scenario_wants_disclaimer",
    "strip_product_disclaimer",
    "template_tool_note",
]
