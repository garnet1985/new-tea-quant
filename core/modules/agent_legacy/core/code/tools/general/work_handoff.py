"""跨 lane 作业转交：strategy → tag / data_* → 接回。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent_legacy.core.code.executor.worker.work_lanes import (
    LANE_DATA_EXT,
    LANE_DATA_OPS,
    LANE_TAG,
    format_task_kind,
)
from core.modules.agent_legacy.core.code.executor.shared.turn_context import get_session_id
from core.modules.agent_legacy.core.code.memory.task_memory import (
    begin_work_handoff,
    complete_work_handoff,
)

_HANDOFF_LANES = frozenset({LANE_TAG, LANE_DATA_EXT, LANE_DATA_OPS})
_DEFAULT_KIND = {
    LANE_TAG: "author",
    LANE_DATA_OPS: "renew",
}


def handoff_work(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """把当前作业转到专科 lane（标签 / 数据扩展 / 数据运维）。"""
    args = dict(arguments or {})
    to_lane = str(args.get("to_lane") or "").strip()
    to_kind = str(args.get("to_kind") or "").strip()
    reason = str(args.get("reason") or "").strip()
    extra = set(args) - {"to_lane", "to_kind", "reason"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    if to_lane not in _HANDOFF_LANES:
        return {
            "ok": False,
            "error": f"to_lane 须为 {', '.join(sorted(_HANDOFF_LANES))}",
        }
    if not to_kind:
        to_kind = _DEFAULT_KIND.get(to_lane, "")
    if to_lane == LANE_DATA_EXT and not to_kind:
        return {
            "ok": False,
            "error": "data_ext 须指定 to_kind：table / data_source / data_contract / …",
        }
    if not to_kind:
        return {"ok": False, "error": "to_kind 不能为空"}
    target = format_task_kind(to_lane, to_kind)
    return begin_work_handoff(
        get_session_id(),
        to_kind=target,
        reason=reason,
    )


def complete_work_handoff_tool(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """专科作业完成后接回原 lane。"""
    args = dict(arguments or {})
    note = str(args.get("note") or "").strip()
    extra = set(args) - {"note"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    return complete_work_handoff(get_session_id(), note=note)
