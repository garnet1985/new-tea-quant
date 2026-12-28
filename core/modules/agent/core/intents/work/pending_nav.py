"""待确认回合分流：confirm | clarify | revise | abort | aside。

产品路径用模型；正则仅无 provider / 失败时弱兜底。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, Literal, Optional

PendingIntent = Literal["confirm", "clarify", "revise", "abort", "aside"]

INTENT_CONFIRM = "confirm"
INTENT_CLARIFY = "clarify"
INTENT_REVISE = "revise"
INTENT_ABORT = "abort"
INTENT_ASIDE = "aside"

_VALID = frozenset(
    {INTENT_CONFIRM, INTENT_CLARIFY, INTENT_REVISE, INTENT_ABORT, INTENT_ASIDE}
)

logger = logging.getLogger(__name__)

_ABORT_RE = re.compile(
    r"("
    r"取消|不要了|先别(跑|做|测)|先不(要|跑|做)|等等|稍等|再说|"
    r"先放|先不问|停下|别跑了"
    r")",
    re.I,
)
_REVISE_RE = re.compile(
    r"("
    r"换(一个|条|种|方案)|重新想|再想想|不是(这个|这条|这样|前者|后者)|"
    r"改(成|为|一下).{0,16}(准则|规则|算法|方案|入场|出场)"
    r")",
    re.I,
)


def classify_pending_regex(
    text: str,
    *,
    pending: str = "",
    conservative: bool = False,
) -> PendingIntent:
    """无模型时的弱兜底：对齐旧 hold / 默认开干语义。

    ``conservative=True``（有 provider 但 LLM 分类失败）：只认显式确认/叫停口令，
    歧义一律追问（clarify）——禁止把无关新请求误当 confirm 开闸写盘。
    """
    raw = str(text or "").strip()
    if not raw:
        return INTENT_CLARIFY
    if _ABORT_RE.search(raw) and not re.search(
        r"(执行|开跑|开干|确认)", raw
    ):
        return INTENT_ABORT
    if _REVISE_RE.search(raw):
        return INTENT_REVISE
    from core.modules.agent.core.intents.work_lanes import (
        is_pending_hold_utterance,
        is_plan_confirm_utterance,
    )

    if is_pending_hold_utterance(raw):
        return INTENT_CLARIFY
    if is_plan_confirm_utterance(raw, loose=True):
        return INTENT_CONFIRM
    # 有 pending：旧默认开干（选方案/补准则也算 confirm）；保守模式不默认
    if str(pending or "").strip() and not conservative and len(raw) <= 200:
        return INTENT_CONFIRM
    return INTENT_CLARIFY


_PENDING_HARD_ABORT_RE = re.compile(
    r"(取消|不要了|先别(跑|做|测|改)|先不(要|跑|做)|别跑了|停下)",
    re.I,
)


def classify_pending_turn(
    text: str,
    *,
    pending: str = "",
    digest: str = "",
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> PendingIntent:
    """pending 子分流：规则先行，歧义才进 LLM 决策点。

    ① 确定性白名单（DEC-11）：pending 下的显式短确认 / 硬叫停不进模型；
    ② 歧义句 → LLM 决策点；LLM 失败 → 保守正则（clarify，不默认开干）；
    ③ 无 provider → 正则弱兜底。
    """
    raw = str(text or "").strip()
    if raw:
        from core.modules.agent.core.intents.work_lanes import (
            is_plan_confirm_utterance,
        )

        if is_plan_confirm_utterance(raw):
            return INTENT_CONFIRM
        if (
            _PENDING_HARD_ABORT_RE.search(raw)
            and not _REVISE_RE.search(raw)
            and not re.search(r"(执行|开跑|开干|确认)", raw)
            and "？" not in raw
            and "?" not in raw
        ):
            return INTENT_ABORT
    pid = str(provider_id or "").strip()
    if pid and str(pending or "").strip():
        decided = _classify_pending_llm(
            text,
            pending=pending,
            digest=digest,
            provider_id=pid,
            billing=billing,
            session_id=session_id,
        )
        if decided is not None:
            return decided
        return classify_pending_regex(text, pending=pending, conservative=True)
    return classify_pending_regex(text, pending=pending)


def _classify_pending_llm(
    text: str,
    *,
    pending: str,
    digest: str,
    provider_id: str,
    billing: Optional[Dict[str, Any]],
    session_id: str = "",
) -> Optional[PendingIntent]:
    from core.modules.agent.contracts import AgentError
    from core.modules.agent.core.infra.llm.complete import (
        accumulate_billing,
        complete_result,
        note_ask,
    )
    from core.modules.agent.core.infra.llm.decision import json_object
    from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
    from core.modules.agent.core.infra.llm.turn_context import get_turn_id
    from core.modules.agent.core.policy.conf import (
        CLASSIFIER_MAX_TOKENS_LIGHT,
        CLASSIFIER_TEMPERATURE,
        PRODUCT_PROVIDER_ID,
    )

    raw = str(text or "").strip()
    if not raw:
        return None
    try:
        extra = None
        if provider_id == PRODUCT_PROVIDER_ID:
            ntq: Dict[str, Any] = {"phase": "navigate", "intent": None}
            turn_id = ""
            if isinstance(billing, dict):
                turn_id = str(billing.get("turn_id") or "").strip()
            if not turn_id:
                turn_id = get_turn_id()
            if turn_id:
                ntq["turn_id"] = turn_id
            extra = {"ntq": ntq}
        from core.modules.agent.core.nav.router import nav_user_with_memory

        user_body = nav_user_with_memory(raw, session_id)
        tip = str(digest or "").strip()
        pend = str(pending or "").strip()
        meta_bits = [f"pending={pend}"]
        if tip:
            meta_bits.append(f"计划一句话：{tip}")
        user_body = f"{user_body}\n\n（{'；'.join(meta_bits)}）"

        messages = [
            {
                "role": "system",
                "content": load_prompt("nav/prompts/pending_turn.md").rstrip(),
            },
            {"role": "user", "content": user_body},
        ]
        result = complete_result(
            messages,
            provider_id=provider_id,
            max_tokens=CLASSIFIER_MAX_TOKENS_LIGHT,
            temperature=CLASSIFIER_TEMPERATURE,
            extra_body=extra,
        )
        accumulate_billing(
            billing, result.ntq if isinstance(result.ntq, dict) else None
        )
        note_ask(
            billing,
            phase="navigate",
            intent="pending_turn",
            messages=messages,
            reply=result.reply,
            usage=result.usage if isinstance(result.usage, dict) else None,
            ntq=result.ntq if isinstance(result.ntq, dict) else None,
            model=str(result.model or ""),
            provider_id=str(result.provider_id or provider_id or ""),
        )
        payload = json_object(result.reply)
        if not isinstance(payload, dict):
            try:
                payload = json.loads(str(result.reply or "").strip())
            except (TypeError, ValueError, json.JSONDecodeError):
                payload = None
        if not isinstance(payload, dict):
            return None
        intent = str(payload.get("intent") or "").strip().lower()
        if intent in _VALID:
            return intent  # type: ignore[return-value]
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("pending turn classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("pending turn classifier unexpected: %s", exc)
    return None


__all__ = [
    "INTENT_ABORT",
    "INTENT_ASIDE",
    "INTENT_CLARIFY",
    "INTENT_CONFIRM",
    "INTENT_REVISE",
    "PendingIntent",
    "classify_pending_regex",
    "classify_pending_turn",
]
