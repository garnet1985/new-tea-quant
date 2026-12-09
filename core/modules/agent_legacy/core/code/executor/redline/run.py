"""红线执行：固定拒引，不列本机策略收益，也不叫模型。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.redline.redline_reply import format_redline_reply
from core.modules.agent_legacy.core.code.executor.shared.track_prompt import track_local_prompt
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog


def run(catalog: ToolCatalog, text: str, *, session_id: str) -> str:
    del catalog
    track_local_prompt(kind="redline", question=text, intent="redline")
    return format_redline_reply(text, session_id=session_id)
