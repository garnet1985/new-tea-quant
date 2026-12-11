"""计划 action 纠偏：旧名 / 误标 → 合法粗 action（confirm 不作 root）。

不猜语义：confirm 是模型漏禁令（classifier.md 已禁止输出），落 unknown 诚实收束；
待确认场景的真实 confirm 语义由 ``router._state_contract`` 在 LLM 之前
以确定性白名单前置接管，不会走到这里。
"""

from __future__ import annotations


def coerce_plan_action(action: str) -> str:
    """把解析到的 action 收成合法粗类。``confirm`` 静默改写为 unknown。"""
    key = str(action or "").strip()
    if key in {"general_chat", "general-chat", "chitchat"}:
        return "chat"
    if key in {"out_of_scope", "confirm"}:
        return "unknown"
    return key