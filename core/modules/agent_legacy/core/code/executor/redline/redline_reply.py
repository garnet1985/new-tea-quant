"""红线答复：委托 ``refuse_guide``（按类型软拒，或硬拒）。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.redline.refuse_guide import format_refuse_guide


def format_redline_reply(text: str, *, session_id: str) -> str:
    """按类型第一次委婉拒绝并引导；同类再问或找茬则硬拒。"""
    return format_refuse_guide(text, session_id=session_id)
