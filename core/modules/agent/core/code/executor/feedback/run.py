"""抱怨或道谢：短句接住，不进说明书。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply


def run(text: str = "") -> str:
    del text
    return load_reply("feedback").strip()
