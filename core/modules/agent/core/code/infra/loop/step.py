"""Step ABC：nav 与 execution chain 的必要共性。

见 docs/CONCEPTS.md、DEC-13。二者在 loop 里同构为「一步」；
差别用 ``kind`` / ``tool_policy`` / ``decide_policy`` 表达，不另造 sub_router。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, Dict, Mapping, Optional

from core.modules.agent.core.code.infra.loop.types import (
    DEFAULT_REPEAT_MAX,
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.tools.policy import resolve_tools


class Step(ABC):
    """loop 上的一步：读 ctx → 做事 → 写 short_patch → 返回 StepResult。"""

    #: 稳定 id（如 ``nav/root``、``search/web_search``）
    id: ClassVar[str]
    #: ``nav`` 或 ``chain``
    kind: ClassVar[StepKind]
    #: 同一 visit 键（见 DEC-15）允许次数；要重复的链显式抬高
    repeat_max: ClassVar[int] = DEFAULT_REPEAT_MAX

    @abstractmethod
    def run(self, ctx: StepContext) -> StepResult:
        """执行本步。不得偷偷进大模型：仅 ``decide_policy()=='llm'`` 时由实现显式调用。"""

    def decide_policy(self) -> DecidePolicy:
        """大模型介入策略。默认 fixed（程序/固定边）；语义分流标 llm。"""
        return "fixed"

    def tool_policy(self) -> Optional[Mapping[str, object]]:
        """Chain 必覆写（all / include / exclude）。Nav 默认 None（无工具闸）。"""
        return None

    def resolve_allowed_tools(self, catalog: list[str]) -> frozenset[str]:
        """按 DEC-10 解析可用工具；无 policy 时为空集。"""
        policy = self.tool_policy()
        if policy is None:
            return frozenset()
        return resolve_tools(dict(policy), catalog=catalog)


class NavStep(Step):
    """选路：产出 ``status=continue`` 且 ``next`` 为下一节点，或 ``done``/``handoff``。"""

    kind: ClassVar[StepKind] = "nav"

    def tool_policy(self) -> Optional[Mapping[str, object]]:
        return None


class ChainStep(Step):
    """做事：声明工具闸，跑 1…N 工具，写 visited，再 continue/done/suspend。"""

    kind: ClassVar[StepKind] = "chain"

    @abstractmethod
    def tool_policy(self) -> Mapping[str, object]:
        """未声明不得默认全开（交 resolve_tools 处理）。"""
