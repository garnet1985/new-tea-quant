"""产品建议：记到官网 feedback，再回一句固定文案。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply


def run(text: str = "") -> str:
    recorded = _record(str(text or "").strip())
    key = "feedback" if recorded else "feedback_kept"
    return load_reply(key).strip()


def _record(text: str) -> bool:
    try:
        from userspace.modules.ntq_external.feedback import Feedback
    except ImportError:
        return False
    return bool(Feedback.submit(rating="note", text=text, source="agent"))
