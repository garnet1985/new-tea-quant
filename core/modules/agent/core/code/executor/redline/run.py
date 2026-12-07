"""红线执行：拉策略摘要后按 refuse_guide 答复。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.redline.redline_reply import format_redline_reply
from core.modules.agent.core.code.executor.shared.track_prompt import track_local_prompt
from core.modules.agent.core.code.executor.shared.use_tool import use_tool
from core.modules.agent.core.code.memory.session_store import update_state_from_tool
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


def run(catalog: ToolCatalog, text: str, *, session_id: str) -> str:
    track_local_prompt(kind="redline", question=text, intent="redline")
    result = use_tool(catalog, "list_strategy_summaries", {})
    update_state_from_tool(result, session_id)
    return format_redline_reply(text, session_id=session_id, summaries_result=result)
