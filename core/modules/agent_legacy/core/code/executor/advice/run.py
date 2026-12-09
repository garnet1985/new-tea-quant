"""用户带来的想法：固定邀请下一步，不叫模型，也不代做决策。

不复读原句、不要求「确认这句」（那是多余的中间态；Nav confirm 仍暂缓）。
"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_reply


def run(text: str) -> str:
    del text  # 原文已在对话里；回复只给下一步，避免复读+假确认
    return load_reply("advice").strip()
