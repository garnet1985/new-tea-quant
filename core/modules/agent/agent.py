"""Agent 门面 — 0.6.2：loop + present + 异步 turn。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.agent.contracts import AgentError, ToolSpec
from core.modules.agent.core.runtime import AgentRuntime


class Agent:
    """AI agent 门面。"""

    _runtime = AgentRuntime()

    @staticmethod
    def list_tools() -> List[ToolSpec]:
        return Agent._runtime.list_tools()

    @staticmethod
    def call_tool(
        name: str, arguments: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return Agent._runtime.call_tool(name, arguments)

    @staticmethod
    def run(
        content: str,
        *,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return Agent._runtime.run(
            content, session_id=session_id, provider_id=provider_id
        )

    @staticmethod
    def start_run(
        content: str,
        *,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return Agent._runtime.start_run(
            content, session_id=session_id, provider_id=provider_id
        )

    @staticmethod
    def get_run_progress(turn_id: str) -> Optional[Dict[str, Any]]:
        return Agent._runtime.get_run_progress(turn_id)

    @staticmethod
    def clear_session(session_id: Optional[str] = None) -> None:
        Agent._runtime.clear_session(session_id)

    @staticmethod
    def clear_task_memory(
        session_id: Optional[str] = None, *, clear_recent: bool = False
    ) -> Dict[str, Any]:
        return Agent._runtime.clear_task_memory(
            session_id, clear_recent=clear_recent
        )

    @staticmethod
    def focus_pending(
        task_id: str, *, session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return Agent._runtime.focus_pending(task_id, session_id=session_id)

    @staticmethod
    def session_history(
        session_id: Optional[str] = None, *, limit: int = 20
    ) -> Dict[str, Any]:
        return Agent._runtime.session_history(session_id, limit=limit)

    @staticmethod
    def remember(text: str, *, session_id: Optional[str] = None) -> List[str]:
        return Agent._runtime.remember(text, session_id=session_id)

    @staticmethod
    def forget(text: str, *, session_id: Optional[str] = None) -> List[str]:
        return Agent._runtime.forget(text, session_id=session_id)

    @staticmethod
    def list_preferences(*, session_id: Optional[str] = None) -> List[str]:
        return Agent._runtime.list_preferences(session_id=session_id)

    @staticmethod
    def get_settings() -> Dict[str, Any]:
        return Agent._runtime.get_settings()

    @staticmethod
    def update_settings(
        *,
        default_provider_id: Optional[str] = None,
        context_prompt: Optional[str] = None,
        preferences: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return Agent._runtime.update_settings(
            default_provider_id=default_provider_id,
            context_prompt=context_prompt,
            preferences=preferences,
        )


__all__ = ["Agent", "AgentError"]
