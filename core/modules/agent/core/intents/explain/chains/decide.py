"""够不够：词面闸先行；材料过闸后一次 LLM 调用完成「相关性判断 + 答案合成」。

- 合成成功且相关 → ``explain_draft`` 落 short，reply 直接呈现
- 判不相干（蹭词材料）→ call search（兜底），接回本支收束链
- 无 provider / 合成失败 → 沿用词面闸结论，reply 走模板拼贴（降级，诚实）
"""

from __future__ import annotations

import json
import logging
from typing import Any, ClassVar, Dict, List, Mapping, Optional

from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

logger = logging.getLogger(__name__)

CHAIN_REPLY = "explain/reply"
CHAIN_GUIDED = "explain/guided_template"

_SYNTH_MAX_HITS = 6
_SYNTH_SNIPPET_CHARS = 500
# 窗口配额：真正文最多占 4 位，保证词面候选至少能进 2 位
# （3 篇选卡 × 2 canonical = 最多 6 篇真正文，不设配额会把词面全部挤出窗口，
#   选卡选错时正确的词面候选就被屏蔽了）
_MODULE_DOC_WINDOW_MAX = 4


def _synth_window(materials: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按排序取合成窗口；真正文超配额时让位，词面/薄壳保底进窗。"""
    window: List[Dict[str, Any]] = []
    md_count = 0
    skipped: List[Dict[str, Any]] = []
    for material in materials:
        if len(window) >= _SYNTH_MAX_HITS:
            break
        if (
            material.get("source") in {"module_doc", "report"}
            and md_count >= _MODULE_DOC_WINDOW_MAX
        ):
            skipped.append(material)
            continue
        if material.get("source") in {"module_doc", "report"}:
            md_count += 1
        window.append(material)
    # 窗口未满时回填被让位的真正文（词面不足时才补）
    for material in skipped:
        if len(window) >= _SYNTH_MAX_HITS:
            break
        window.append(material)
    return window


class _DecideBase(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    enough_next: ClassVar[str]
    path_tag: ClassVar[str]

    def decide_policy(self) -> DecidePolicy:
        # 材料过词面闸后由 LLM 判断并合成；无 provider 退词面闸 + 模板拼贴
        return "llm"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        enough = bool(ctx.short.get("wiki_enough"))
        path = list(ctx.short.get("path") or []) + [self.path_tag]
        bill = ctx.billing if isinstance(ctx.billing, dict) else None
        patch: Dict[str, Any] = {"path": path}
        reason = "lexical"
        if enough:
            verdict = synthesize_answer(
                str(ctx.user_text or ""),
                list(ctx.short.get("explain_hits") or []),
                provider_id=str(ctx.provider_id or "").strip(),
                billing=bill,
            )
            if verdict is None:
                # LLM 不可用/失败：沿用词面闸结论，无草稿（reply 模板拼贴降级）
                pass
            elif verdict.get("relevant") is False:
                patch.update({"wiki_enough": False, "enough_reason": "llm_reject", "need_search": True})
                return StepResult(
                    status="call",
                    call_intent="search",
                    return_to=self.enough_next,
                    summary=f"{self.id} → call search (llm_reject)",
                    short_patch=patch,
                )
            else:
                answer = str(verdict.get("answer") or "").strip()
                if answer:
                    patch["explain_draft"] = answer
                    patch["wiki_enough"] = True
                    patch["enough_reason"] = "llm_synth"
                    reason = "llm_synth"
        if "enough_reason" not in patch:
            patch["enough_reason"] = reason
        if "wiki_enough" not in patch:
            patch["wiki_enough"] = enough
        if patch["wiki_enough"]:
            return StepResult(
                status="continue",
                next=self.enough_next,
                summary=f"{self.id} → {self.enough_next} ({reason})",
                short_patch=patch,
            )
        patch["need_search"] = True
        return StepResult(
            status="call",
            call_intent="search",
            return_to=self.enough_next,
            summary=f"{self.id} → call search ({patch['enough_reason']})",
            short_patch=patch,
        )


class ExplainDecideConceptChain(_DecideBase):
    id: ClassVar[str] = "explain/decide_concept"
    enough_next: ClassVar[str] = CHAIN_REPLY
    path_tag: ClassVar[str] = "decide_concept"


class ExplainDecideReportChain(_DecideBase):
    id: ClassVar[str] = "explain/decide_report"
    enough_next: ClassVar[str] = CHAIN_GUIDED
    path_tag: ClassVar[str] = "decide_report"


class ExplainDecideCodeChain(_DecideBase):
    id: ClassVar[str] = "explain/decide_code"
    enough_next: ClassVar[str] = CHAIN_REPLY
    path_tag: ClassVar[str] = "decide_code"


def synthesize_answer(
    question: str,
    materials: List[Dict[str, Any]],
    *,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """一次调用：判断材料相关性并合成回答。

    返回 ``{"relevant": bool, "answer": str}`` 或 None（无 provider / 失败，
    调用方沿用词面闸结论，不瞎编）。
    """
    pid = str(provider_id or "").strip()
    if not pid or not question.strip() or not materials:
        return None
    from core.modules.agent.core.infra.llm.decision import json_object

    lines: List[str] = []
    for hit in _synth_window(materials):
        text = (hit.get("text") or hit.get("title") or "").replace("\n", " ")
        label = hit.get("path") or hit.get("title") or hit.get("module") or hit.get("source") or ""
        # 窗口按来源分档：真正文 > 选卡页 > 检索片段
        if hit.get("source") in {"module_doc", "report"}:
            cap = 1200
        elif hit.get("source") == "wiki_doc":
            cap = 800
        else:
            cap = _SYNTH_SNIPPET_CHARS
        lines.append(f"- [{label}] {text[:cap]}")
    user = f"用户问题：{question}\n\n本机检索材料：\n" + "\n".join(lines)
    try:
        from core.modules.agent.core.infra.llm.complete import (
            complete_result,
            note_ask,
        )
        from core.modules.agent.core.infra.llm.turn_context import get_turn_id
        from core.modules.agent.core.policy.conf import (
            EXPLAIN_SYNTH_MAX_TOKENS,
            EXPLAIN_SYNTH_TEMPERATURE,
            PRODUCT_PROVIDER_ID,
        )

        system = (
            load_prompt("intents/explain/prompts/answer_style.md").rstrip()
            + "\n\n"
            + load_prompt("intents/explain/prompts/synthesize.md").rstrip()
        )
        extra = None
        if pid == PRODUCT_PROVIDER_ID:
            ntq: Dict[str, Any] = {"phase": "act", "intent": "explain_synth"}
            turn_id = get_turn_id()
            if turn_id:
                ntq["turn_id"] = turn_id
            extra = {"ntq": ntq}
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        result = complete_result(
            messages,
            provider_id=pid,
            max_tokens=EXPLAIN_SYNTH_MAX_TOKENS,
            temperature=EXPLAIN_SYNTH_TEMPERATURE,
            extra_body=extra,
        )
        note_ask(
            billing,
            phase="act",
            intent="explain_synth",
            messages=messages,
            reply=result.reply,
            usage=result.usage if isinstance(result.usage, dict) else None,
            model=str(result.model or ""),
            provider_id=str(result.provider_id or pid),
        )
        payload = json_object(result.reply)
        if not isinstance(payload, dict):
            try:
                payload = json.loads(str(result.reply or "").strip())
            except (TypeError, ValueError, json.JSONDecodeError):
                payload = None
        if isinstance(payload, dict) and isinstance(payload.get("relevant"), bool):
            payload["answer"] = str(payload.get("answer") or "").strip()
            return payload
        return None
    except Exception as exc:
        logger.warning("explain synthesis failed: %s", exc)
        return None