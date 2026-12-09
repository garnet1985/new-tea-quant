"""按车道把记忆投影拼进本轮 messages。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent_legacy.core.code.context.context_pack import build_session_memory
from core.modules.agent_legacy.core.code.context.projection_pack import (
    pack_context_layers,
    session_memory_verbatim_for_lane,
)
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_prompt
from core.modules.agent_legacy.core.code.userspace.prompts import append_userspace_prompt


def memory_messages(
    session_id: str,
    *,
    lane: str = "narrow",
) -> tuple[List[Dict[str, str]], Dict[str, Any]]:
    """按车道拼投影；返回 (messages, pack 可观测)。"""
    packed = pack_context_layers(session_id, lane=lane)
    block = str(packed.get("text") or "").strip()
    messages: List[Dict[str, str]] = []
    preamble = append_userspace_prompt(
        load_prompt("global/session_preamble.md").rstrip(),
        "context",
    )
    if block or "用户扩展" in preamble:
        content = preamble if not block else preamble + "\n" + block
        messages.append({"role": "system", "content": content})
    verbatim = session_memory_verbatim_for_lane(lane)
    mem = build_session_memory(session_id, verbatim_turns=verbatim)
    messages.extend(mem)
    meta = {
        "lane": packed.get("lane"),
        "budget_chars": packed.get("budget_chars"),
        "layer_chars": packed.get("used_chars"),
        "layers_kept": packed.get("layers_kept"),
        "layers_dropped": packed.get("layers_dropped"),
        "session_memory_chars": sum(len(str(m.get("content") or "")) for m in mem),
        "projection_chars": sum(len(str(m.get("content") or "")) for m in messages),
    }
    return messages, meta
