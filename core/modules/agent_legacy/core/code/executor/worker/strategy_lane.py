"""兼容入口：实现已迁至 ``work_lanes``。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.worker.work_lanes import (
    LANE_STRATEGY,
    STRATEGY_KINDS,
    format_task_kind,
    infer_strategy_kind,
    infer_work_lane,
    parse_strategy_task_kind,
    resolve_strategy_allowlist,
    resolve_work_tool_gate,
)

__all__ = [
    "LANE_STRATEGY",
    "STRATEGY_KINDS",
    "infer_work_lane",
    "infer_strategy_kind",
    "resolve_strategy_allowlist",
    "parse_strategy_task_kind",
    "resolve_work_tool_gate",
    "format_task_kind",
]
