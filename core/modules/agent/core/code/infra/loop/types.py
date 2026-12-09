"""Loop 契约类型。nav 与 execution chain 共用。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

StepKind = Literal["nav", "chain"]
# call = 借用别的 intent 链路，做完必须接回；handoff = 走错箱，转让所有权
StepStatus = Literal["done", "continue", "suspend", "call", "handoff"]
DecidePolicy = Literal["llm", "rule", "fixed"]

# 同 bubble 防环硬顶（loop runner 强制；不靠模型自觉）
CALL_STACK_MAX = 1  # 同时只允许一层 borrow；禁止 call 套 call
HANDOFF_HOPS_MAX = 1  # 同 bubble 最多转让一次；禁止 A→B→A
DEFAULT_REPEAT_MAX = 1  # 同一 visit 键默认只许 1 次；链可声明更高


@dataclass
class StepContext:
    """一步执行时可读的上下文（投影 + short 指针；不是第二套 Memory）。"""

    user_text: str
    session_id: str
    provider_id: str = ""
    short: Dict[str, Any] = field(default_factory=dict)
    billing: Optional[Dict[str, Any]] = None
    extras: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StepResult:
    """nav / chain 跑完一步后的统一结果。"""

    status: StepStatus
    # continue：下一步节点 id（intent、chain、或子 nav 挂载点）
    next: Optional[str] = None
    output: Optional[str] = None
    # call：借用的目标 intent；接回点（链 id）；callee 不得再 call/handoff 除非清栈
    call_intent: Optional[str] = None
    return_to: Optional[str] = None
    # handoff：转让后的目标 intent（由对方收束；不自动回原 intent）
    handoff_intent: Optional[str] = None
    short_patch: Dict[str, Any] = field(default_factory=dict)
    tools_seen: List[Dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    miss: bool = False


# 过渡别名：旧骨架名
ChainOutcome = StepResult
