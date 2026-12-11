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
# 窗口配额（按来源分组）：真正文 ≤3、选卡页 ≤2、词面保底 ≥2。
# 教训：只限 module_doc 不够——3 篇选卡 × 2 canonical 的真正文 + 选卡页正文
# 能把 6 位窗口占满，词面候选一条进不来（选卡选错时正确材料被屏蔽）。
_MODULE_DOC_WINDOW_MAX = 3
_WIKI_DOC_WINDOW_MAX = 2
_LEXICAL_WINDOW_MIN = 2


def _synth_window(materials: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按来源配额组装合成窗口：module_doc≤3、wiki_doc≤2、词面保底≥2，余量按序回填。"""

    def bucket_of(material: Dict[str, Any]) -> str:
        source = str(material.get("source") or "")
        if source in {"module_doc", "report"}:
            return "module"
        if source == "wiki_doc":
            return "wiki"
        if source in {"wiki", "index"}:
            return "lexical"
        return "other"

    # 材料已按 _ranked 排序（真正文>选卡页>词面）；分桶保持各自内部顺序
    buckets: Dict[str, List[Dict[str, Any]]] = {"module": [], "wiki": [], "lexical": [], "other": []}
    for material in materials:
        buckets[bucket_of(material)].append(material)

    window: List[Dict[str, Any]] = []
    window.extend(buckets["module"][:_MODULE_DOC_WINDOW_MAX])
    # 词面保底：先占 2 位，不被前两层挤掉
    window.extend(buckets["lexical"][:_LEXICAL_WINDOW_MIN])
    # 剩余名额：选卡页优先，再回填真正文，再补词面
    rest: List[Dict[str, Any]] = []
    rest.extend(buckets["wiki"][:_WIKI_DOC_WINDOW_MAX])
    rest.extend(buckets["module"][_MODULE_DOC_WINDOW_MAX:])
    rest.extend(buckets["lexical"][_LEXICAL_WINDOW_MIN:])
    rest.extend(buckets["other"])
    for material in rest:
        if len(window) >= _SYNTH_MAX_HITS:
            break
        window.append(material)
    return window[:_SYNTH_MAX_HITS]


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