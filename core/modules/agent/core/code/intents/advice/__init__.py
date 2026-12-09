"""intent=advice：策略想法 → 本地扫描 → 可选 call search → 邀请验证/扫描。"""

from core.modules.agent.core.code.intents.advice.chains import (
    AdviceDecideSearchChain,
    AdviceLocalScanChain,
    AdviceReplyChain,
    needs_external_search,
)
from core.modules.agent.core.code.intents.advice.run import run

__all__ = [
    "AdviceLocalScanChain",
    "AdviceDecideSearchChain",
    "AdviceReplyChain",
    "needs_external_search",
    "run",
]
