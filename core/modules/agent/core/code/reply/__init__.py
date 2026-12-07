"""回复服务：present 模版套用 + 多问收尾拼装。"""

from core.modules.agent.core.code.reply.finalize import (
    PRODUCT_DISCLAIMER,
    merge_queue_replies,
    present_outcome,
)
from core.modules.agent.core.code.reply.present import (
    known_scenarios,
    load_template,
    record_tool_seen,
    resolve_present_scenario,
    run_present,
    template_tool_note,
)

__all__ = [
    "PRODUCT_DISCLAIMER",
    "known_scenarios",
    "load_template",
    "merge_queue_replies",
    "present_outcome",
    "record_tool_seen",
    "resolve_present_scenario",
    "run_present",
    "template_tool_note",
]
