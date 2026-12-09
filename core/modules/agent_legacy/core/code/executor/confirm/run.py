"""缺关键信息：固定确认句，不再叫模型。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_reply


def run(text: str) -> str:
    shown = str(text or "").strip() or "这一步"
    return load_reply("confirm", variables={"text": shown}).strip()
