"""用户带来的想法：固定邀请，不叫模型，也不代做决策。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply


def run(text: str) -> str:
    shown = str(text or "").strip() or "这个想法"
    return load_reply("advice", variables={"text": shown}).strip()
