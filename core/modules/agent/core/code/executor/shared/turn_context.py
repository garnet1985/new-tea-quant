"""本轮 Agent.run 的 ntq turn_id（contextvar，供 ask / 工具侧补全复用）。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Optional

_turn_id: ContextVar[str] = ContextVar("ntq_agent_turn_id", default="")


def get_turn_id() -> str:
    return str(_turn_id.get() or "").strip()


def set_turn_id(turn_id: str) -> Token:
    return _turn_id.set(str(turn_id or "").strip())


def reset_turn_id(token: Optional[Token] = None) -> None:
    if token is not None:
        _turn_id.reset(token)
    else:
        _turn_id.set("")
