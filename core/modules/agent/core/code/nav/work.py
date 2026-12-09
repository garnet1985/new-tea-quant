"""nav/work：扫描 | 策略 | 标签 | 数据 | 分析 | 后处理 | 通用。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict

from core.modules.agent.core.code.infra.loop.step import NavStep
from core.modules.agent.core.code.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.code.intents.work.classify import resolve_entry


class WorkNavStep(NavStep):
    id: ClassVar[str] = "nav/work"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        branch, sub, next_id = resolve_entry(ctx.user_text)
        patch: Dict[str, Any] = {
            "intent": "work",
            "work_branch": branch,
            "work_entry": next_id,
        }
        if sub:
            patch["work_sub"] = sub
        return StepResult(
            status="continue",
            next=next_id,
            summary=f"nav/work → {next_id}",
            short_patch=patch,
        )


def route(text: str = "", *, short: Dict[str, Any] | None = None) -> str:
    """选出入口 chain id。``short`` 预留续跑；有 ``work_entry`` 则沿用。"""
    if short:
        pinned = str(short.get("work_entry") or "").strip()
        if pinned.startswith("work/"):
            return pinned
    return resolve_entry(text)[2]
