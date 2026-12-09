"""产品建议：记到官网 feedback，再按语气回固定文案。"""

from __future__ import annotations

import re

from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import load_reply

# Nav tone=frustrated，或话里明显火大 → 先安抚
_UPSET_RE = re.compile(
    r"(气死|愤怒|火大|生气|投诉|骗子|坑爹|坑人|垃圾|废物|滚蛋|太差|失望透顶|忍无可忍)",
)


def run(text: str = "", *, tone: str = "neutral") -> str:
    body = str(text or "").strip()
    recorded = _record(body)
    upset = _is_upset(body, tone)
    if upset:
        key = "feedback_upset" if recorded else "feedback_upset_kept"
    else:
        key = "feedback" if recorded else "feedback_kept"
    return load_reply(key).strip()


def _is_upset(text: str, tone: str) -> bool:
    if str(tone or "").strip().lower() == "frustrated":
        return True
    return bool(_UPSET_RE.search(text or ""))


def _record(text: str) -> bool:
    try:
        from userspace.modules.ntq_external.feedback import Feedback
    except ImportError:
        return False
    return bool(Feedback.submit(rating="note", text=text, source="agent"))
