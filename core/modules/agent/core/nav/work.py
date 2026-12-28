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
from core.modules.agent.core.intents.work.classify import (
    resolve_entry,
    resolve_entry_regex,
)
from core.modules.agent.core.intents.work.confirm import pin_entry_from_task


class WorkNavStep(NavStep):
    id: ClassVar[str] = "nav/work"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "llm"

    def run(self, ctx: StepContext) -> StepResult:
        pinned = pin_entry_from_task(ctx.session_id)
        if pinned:
            next_id = pinned
            branch = next_id.split("/", 1)[-1].split("_", 1)[0]
            sub = ""
            source = "pinned"
        else:
            pid = str(ctx.provider_id or "").strip()
            branch, sub, next_id = resolve_entry(
                ctx.user_text,
                provider_id=pid,
                billing=ctx.billing if isinstance(ctx.billing, dict) else None,
                session_id=ctx.session_id,
            )
            source = "model" if pid else "regex"
        patch: Dict[str, Any] = {
            "intent": "work",
            "work_branch": branch,
            "work_entry": next_id,
            "work_entry_source": source,
        }
        if sub:
            patch["work_sub"] = sub
        if pinned:
            patch["pinned_entry"] = True
        return StepResult(
            status="continue",
            next=next_id,
            summary=f"nav/work → {next_id} ({source})",
            short_patch=patch,
        )


def route(text: str = "", *, short: Dict[str, Any] | None = None) -> str:
    """选出入口 chain id。``short`` 预留续跑；有 ``work_entry`` 则沿用。

    无 provider 的探针走正则（UT）；产品路径经 WorkNavStep 用模型。
    """
    if short:
        pinned = str(short.get("work_entry") or "").strip()
        if pinned.startswith("work/"):
            return pinned
    return resolve_entry_regex(text)[2]
