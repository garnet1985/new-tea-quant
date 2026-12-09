"""search / web_search chain — tools: include web_search/read_url 等。"""

from __future__ import annotations

from typing import ClassVar, Mapping

from core.modules.agent.core.code.infra.loop.step import ChainStep
from core.modules.agent.core.code.infra.loop.types import StepContext, StepKind, StepResult


class WebSearchChain(ChainStep):
    id: ClassVar[str] = "search/web_search"
    kind: ClassVar[StepKind] = "chain"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["web_search", "read_url"]}

    def run(self, ctx: StepContext) -> StepResult:
        raise NotImplementedError("search.web_search 待实现")


# 过渡：旧模块级常量 / 函数
TOOL_POLICY = WebSearchChain().tool_policy()


def run(*_a, **_k):
    raise NotImplementedError("search.web_search 待实现")
