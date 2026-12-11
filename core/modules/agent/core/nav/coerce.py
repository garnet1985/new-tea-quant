"""计划 action 纠偏：误标 confirm 收成 unknown（confirm 不作总门）。

不猜语义：confirm 是模型漏禁令（classifier.md 已禁止输出），落 unknown 诚实收束；
待确认场景的真实 confirm 语义由 ``router._state_contract`` 在 LLM 之前
以确定性白名单前置接管，不会走到这里。
"""

from __future__ import annotations


def coerce_plan_action(action: str) -> str:
    """``confirm`` 不是总门 intent，误标收成 unknown。其余原样返回，由白名单再收。"""
    key = str(action or "").strip()
    if key == "confirm":
        return "unknown"
    return key