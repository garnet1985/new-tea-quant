"""运行时宿主：tools 已接；loop / intents 按流程图逐步迁入。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.agent.contracts import AgentError, ToolSpec
from core.modules.agent.core.code.infra.memory.session_store import (
    clear_session,
    default_session_id,
    forget_preference,
    load_preferences,
    remember_preference,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import run_tool


class AgentRuntime:
    def __init__(self) -> None:
        self._catalog = ToolCatalog()

    def list_tools(self) -> List[ToolSpec]:
        return self._catalog.list_tools()

    def call_tool(
        self, name: str, arguments: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return run_tool(self._catalog, name, arguments)

    def run(
        self,
        content: str,
        *,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        raise AgentError(
            "modules.agent 重构中：loop/intent 尚未接线。"
            "产品路径请使用 modules.agent_legacy。"
        )

    def start_run(
        self,
        content: str,
        *,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        raise AgentError(
            "modules.agent 重构中：异步 run 尚未接线。"
            "产品路径请使用 modules.agent_legacy。"
        )

    def get_run_progress(self, turn_id: str) -> Optional[Dict[str, Any]]:
        return None

    def clear_session(self, session_id: Optional[str] = None) -> None:
        clear_session(session_id or default_session_id())

    def remember(self, text: str, *, session_id: Optional[str] = None) -> None:
        remember_preference(text)

    def forget(self, text: str, *, session_id: Optional[str] = None) -> None:
        forget_preference(text)

    def list_preferences(self, *, session_id: Optional[str] = None) -> List[str]:
        return load_preferences()
