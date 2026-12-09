"""完全听不懂对方在问什么：固定文案，不再叫模型。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent_legacy.core.code.executor.shared.track_prompt import track_local_prompt


def run(text: str) -> str:
    track_local_prompt(kind="unknown", question=text, intent="unknown")
    return load_reply("unknown").strip()
