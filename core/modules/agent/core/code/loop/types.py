"""Loop 契约类型。nav 与 execution chain 共用。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

StepKind = Literal["nav", "chain"]
StepStatus = Literal["done", "continue", "suspend", "handoff"]
DecidePolicy = Literal["llm", "rule", "fixed"]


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
    handoff_intent: Optional[str] = None
    short_patch: Dict[str, Any] = field(default_factory=dict)
    tools_seen: List[Dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    miss: bool = False


# 过渡别名：旧骨架名
ChainOutcome = StepResult
