"""本轮 Agent.run 的 ntq turn_id / session_id / billing（contextvar，供 ask / 工具侧复用）。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any, Dict, Optional

from core.modules.agent.core.policy.conf import DEFAULT_SESSION_ID

_turn_id: ContextVar[str] = ContextVar("ntq_agent_turn_id", default="")
_session_id: ContextVar[str] = ContextVar("ntq_agent_session_id", default="")
_billing: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "ntq_agent_billing", default=None
)
_provider_id: ContextVar[str] = ContextVar("ntq_agent_provider_id", default="")
# UI 轮询用的进度回合。和官网结算 turn_id 不是同一个。
_progress_turn_id: ContextVar[str] = ContextVar("ntq_agent_progress_turn_id", default="")


def get_turn_id() -> str:
    return str(_turn_id.get() or "").strip()


def set_turn_id(turn_id: str) -> Token:
    return _turn_id.set(str(turn_id or "").strip())


def reset_turn_id(token: Optional[Token] = None) -> None:
    if token is not None:
        _turn_id.reset(token)
    else:
        _turn_id.set("")


def get_session_id() -> str:
    sid = str(_session_id.get() or "").strip()
    return sid or DEFAULT_SESSION_ID


def set_session_id(session_id: str) -> Token:
    return _session_id.set(str(session_id or "").strip())


def reset_session_id(token: Optional[Token] = None) -> None:
    if token is not None:
        _session_id.reset(token)
    else:
        _session_id.set("")


def get_billing() -> Optional[Dict[str, Any]]:
    raw = _billing.get()
    return raw if isinstance(raw, dict) else None


def set_billing(billing: Optional[Dict[str, Any]]) -> Token:
    return _billing.set(billing if isinstance(billing, dict) else None)


def reset_billing(token: Optional[Token] = None) -> None:
    if token is not None:
        _billing.reset(token)
    else:
        _billing.set(None)


def get_provider_id() -> str:
    return str(_provider_id.get() or "").strip()


def set_provider_id(provider_id: str) -> Token:
    return _provider_id.set(str(provider_id or "").strip())


def reset_provider_id(token: Optional[Token] = None) -> None:
    if token is not None:
        _provider_id.reset(token)
    else:
        _provider_id.set("")


def get_progress_turn_id() -> str:
    return str(_progress_turn_id.get() or "").strip()


def set_progress_turn_id(turn_id: str) -> Token:
    return _progress_turn_id.set(str(turn_id or "").strip())


def reset_progress_turn_id(token: Optional[Token] = None) -> None:
    if token is not None:
        _progress_turn_id.reset(token)
    else:
        _progress_turn_id.set("")
