"""固定品牌短介，不再叫模型。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_reply


def run(text: str = "") -> str:
    del text
    return load_reply("intro").strip()
