"""运行时宿主：整轮 RunLoop + tools + 异步 turn_jobs。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.agent.contracts import ToolSpec
from core.modules.agent.core.infra.memory.session_store import (
    clear_session,
    clear_task_memory,
    default_session_id,
    forget_preference,
    load_default_provider_id,
    load_preferences,
    recent_turns,
    remember_preference,
    replace_preferences,
    save_default_provider_id,
)
from core.modules.agent.core.infra.userspace.prompts import (
    load_userspace_prompt_snippet,
    save_userspace_prompt_snippet,
)
from core.modules.agent.core.pipeline import RunLoop
from core.modules.agent.core.policy.conf import (
    PREFERENCE_MAX_CHARS,
    PREFERENCE_MAX_RULES,
    SETTINGS_CONTEXT_PROMPT_LANE,
    USERSPACE_PROMPT_SNIPPET_MAX_CHARS,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.tools.tool_runner import run_tool


class AgentRuntime:
    def __init__(self) -> None:
        self._catalog = ToolCatalog()
        self._loop = RunLoop(self._catalog)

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
        return self._loop.run(
            content, session_id=session_id, provider_id=provider_id
        )

    def start_run(
        self,
        content: str,
        *,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        from core.modules.agent.core.turn_jobs import start_turn

        sid = session_id or default_session_id()

        def _run(
            text: str,
            *,
            session_id: Optional[str] = None,
            provider_id: Optional[str] = None,
        ) -> Dict[str, Any]:
            return self.run(text, session_id=session_id, provider_id=provider_id)

        return start_turn(
            content=content,
            session_id=sid,
            provider_id=provider_id,
            run_fn=_run,
        )

    def get_run_progress(self, turn_id: str) -> Optional[Dict[str, Any]]:
        from core.modules.agent.core.turn_jobs import get_turn_progress

        return get_turn_progress(turn_id)

    def focus_pending(
        self, task_id: str, *, session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """点架子上的一件，放回栈顶。不调用模型。"""
        from core.modules.agent.contracts import AgentError
        from core.modules.agent.core.infra.memory.task_memory import (
            pending_frame_view,
            restore_shelf,
        )

        sid = session_id or default_session_id()
        wanted = str(task_id or "").strip()
        if not wanted:
            raise AgentError("缺少要放回的任务")
        restored = restore_shelf(sid, wanted)
        if restored is None:
            raise AgentError("架子上没有这件")
        return {
            "session_id": sid,
            "focused": str(restored.get("id") or ""),
            "pending_frames": pending_frame_view(sid),
        }

    def clear_session(self, session_id: Optional[str] = None) -> None:
        clear_session(session_id or default_session_id())

    def clear_task_memory(
        self,
        session_id: Optional[str] = None,
        *,
        clear_recent: bool = False,
    ) -> Dict[str, Any]:
        return clear_task_memory(
            session_id or default_session_id(), clear_recent=clear_recent
        )

    def session_history(
        self, session_id: Optional[str] = None, *, limit: int = 20
    ) -> Dict[str, Any]:
        sid = session_id or default_session_id()
        from core.modules.agent.core.infra.memory.task_memory import pending_frame_view

        return {
            "session_id": sid,
            "messages": recent_turns(sid, limit=max(1, int(limit))),
            "pending_frames": pending_frame_view(sid),
        }

    def remember(self, text: str, *, session_id: Optional[str] = None) -> List[str]:
        del session_id
        return remember_preference(text)

    def forget(self, text: str, *, session_id: Optional[str] = None) -> List[str]:
        del session_id
        return forget_preference(text)

    def list_preferences(self, *, session_id: Optional[str] = None) -> List[str]:
        del session_id
        return load_preferences()

    def get_settings(self) -> Dict[str, Any]:
        lane = SETTINGS_CONTEXT_PROMPT_LANE
        return {
            "default_provider_id": load_default_provider_id(),
            "context_prompt": load_userspace_prompt_snippet(lane),
            "context_prompt_lane": lane,
            "context_prompt_max_chars": USERSPACE_PROMPT_SNIPPET_MAX_CHARS,
            "preferences": load_preferences(),
            "preference_max_rules": PREFERENCE_MAX_RULES,
            "preference_max_chars": PREFERENCE_MAX_CHARS,
        }

    def update_settings(
        self,
        *,
        default_provider_id: Optional[str] = None,
        context_prompt: Optional[str] = None,
        preferences: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if default_provider_id is not None:
            save_default_provider_id(default_provider_id)
        if context_prompt is not None:
            save_userspace_prompt_snippet(
                SETTINGS_CONTEXT_PROMPT_LANE, context_prompt
            )
        if preferences is not None:
            replace_preferences(preferences)
        return self.get_settings()
