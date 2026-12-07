"""有会员凭证时把本地固定回复报到官网；失败忽略。"""

from __future__ import annotations


def track_local_prompt(*, kind: str, question: str, intent: str) -> None:
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.ai import member_channel

        if not ntq_enabled() or not member_channel.member_token():
            return
        member_channel.track_prompt(
            kind=kind,
            question=question,
            intent=intent,
            phase="act",
        )
    except Exception:
        return
