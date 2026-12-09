"""search / local_lookup chain — tools: include 本地只读探查。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import StepContext, StepKind, StepResult


class LocalLookupChain(ChainStep):
    id: ClassVar[str] = "search/local_lookup"
    kind: ClassVar[StepKind] = "chain"

    def tool_policy(self) -> Mapping[str, object]:
        # 落地时填具体工具名；未填 = include 空 = 不可调工具
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        raise NotImplementedError("search.local_lookup 待实现")


TOOL_POLICY = LocalLookupChain().tool_policy()


def run(*_a, **_k):
    raise NotImplementedError("search.local_lookup 待实现")
