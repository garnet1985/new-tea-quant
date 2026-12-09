"""intent=identity：无分支；唯一 chain = 固定品牌短介。

边界要窄：只「你是谁 / NTQ·新茶是什么 / 能做什么」。
打招呼 → chat；用法/架构深问 → explain；找答案 → search。
"""

from core.modules.agent.core.code.intents.identity.chains.intro import IdentityIntroChain

__all__ = ["IdentityIntroChain"]
