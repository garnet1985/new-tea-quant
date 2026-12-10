"""DEPRECATED — legacy 队列分发；由 ``infra/loop`` + ``intents`` 取代后删除。

仅供 ``pipeline.RunLoop`` 与既有 billing 测试；新接线勿再扩。
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from core.modules.agent.core.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.tools.tool_catalog import ToolCatalog

Job = Tuple[str, str, bool]


def jobs_from_route(decision: Any, text: str) -> List[Job]:
    """只认 ``plan``（用户顺序）。没有计划就空列表。"""
    plan = getattr(decision, "plan", ())
    if not isinstance(plan, tuple) or not plan:
        return []
    jobs: List[Job] = []
    for item in plan:
        action = str(getattr(item, "action", "") or "unknown")
        slice_text = str(getattr(item, "text", "") or "").strip() or text
        continues = bool(getattr(item, "continues", False))
        jobs.append((action, slice_text or text, continues))
    return jobs


def run_queue(
    catalog: ToolCatalog,
    decision: Any,
    text: str,
    *,
    steps: int,
    session_id: str,
    provider_id: str,
    billing: Dict[str, Any],
) -> Tuple[str, bool]:
    """按 plan 顺序拼段；legacy 固定文案 intent 走 load_reply。"""
    del catalog, steps, provider_id, billing  # legacy stub
    jobs = jobs_from_route(decision, text)
    if not jobs:
        return load_reply("unknown"), False
    parts: List[str] = []
    for action, _slice, _continues in jobs:
        parts.append(_legacy_reply(action, session_id=session_id))
    return "\n\n".join(p for p in parts if p).strip() or load_reply("unknown"), False


def _legacy_reply(action: str, *, session_id: str) -> str:
    del session_id
    key = str(action or "").strip()
    # identity / redline / advice / unknown 等固定段
    try:
        if key in {"identity", "redline", "advice", "unknown", "feedback", "chat"}:
            return load_reply(key if key != "identity" else "whoiam")
    except KeyError:
        pass
    try:
        return load_reply(key)
    except KeyError:
        return load_reply("unknown")
