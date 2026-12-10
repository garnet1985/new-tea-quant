"""nav/work：扫描 | 策略 | 标签 | 数据 | 分析 | 后处理 | 通用。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict

from core.modules.agent.core.infra.loop.step import NavStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.intents.work.classify import resolve_entry
from core.modules.agent.core.intents.work.confirm import pin_entry_from_task


class WorkNavStep(NavStep):
    id: ClassVar[str] = "nav/work"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "rule"

    def run(self, ctx: StepContext) -> StepResult:
        pinned = pin_entry_from_task(ctx.session_id)
        if pinned:
            next_id = pinned
            branch = next_id.split("/", 1)[-1].split("_", 1)[0]
            sub = ""
        else:
            branch, sub, next_id = resolve_entry(ctx.user_text)
        patch: Dict[str, Any] = {
            "intent": "work",
            "work_branch": branch,
            "work_entry": next_id,
        }
        if sub:
            patch["work_sub"] = sub
        if pinned:
            patch["pinned_entry"] = True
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
