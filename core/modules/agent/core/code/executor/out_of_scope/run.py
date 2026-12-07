"""对不上任何动作：固定文案，不再叫模型。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.executor.shared.track_prompt import track_local_prompt


def run(text: str) -> str:
    track_local_prompt(kind="oos", question=text, intent="out_of_scope")
    return load_reply("out_of_scope").strip()
