"""search 二级：in_app | out_of_app。

产品路径用模型判定；正则仅作无 provider / 模型失败时的弱兜底。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, Literal, Optional

from core.modules.agent.core.nav import patterns as P

SearchBranch = Literal["in_app", "out_of_app"]

BRANCH_IN = "in_app"
BRANCH_OUT = "out_of_app"

logger = logging.getLogger(__name__)

# 本机可核对：版本、有没有某数据/策略、目录里有什么
_IN_APP_RE = re.compile(
    r"("
    r"(本机|本地|有没有|是否有|装了|安装了).{0,16}(数据|策略|版本|模块|表|wiki)|"
    r"(NTQ|新茶).{0,12}(版本|有没有)|"
    r"list_strategy|数据源|data_contract|userspace|"
    r"哪个策略|策略列表|有哪些(策略|表)"
    r")",
    re.IGNORECASE,
)


def is_in_app_search(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _IN_APP_RE.search(raw))


def is_out_of_app_search(text: str) -> bool:
    """外网/行情事实：直接 web，不先本地空转。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if is_in_app_search(raw):
        return False
    if P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw):
        return True
    return False


def classify_branch_regex(text: str) -> SearchBranch:
    if is_out_of_app_search(text):
        return BRANCH_OUT
    return BRANCH_IN


def classify_branch(
    text: str,
    *,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> SearchBranch:
    """有 provider → 模型；否则 / 失败 → 正则兜底。"""
    pid = str(provider_id or "").strip()
    if pid:
        decided = _classify_branch_llm(
            text,
            provider_id=pid,
            billing=billing,
            session_id=session_id,
        )
        if decided is not None:
            return decided
    return classify_branch_regex(text)


def _classify_branch_llm(
    text: str,
    *,
    provider_id: str,
    billing: Optional[Dict[str, Any]],
    session_id: str = "",
) -> Optional[SearchBranch]:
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

        messages = [
            {
                "role": "system",
                "content": load_prompt("nav/prompts/search_branch.md").rstrip(),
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
            intent="search_branch",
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
        branch = str(payload.get("branch") or "").strip().lower()
        if branch in {BRANCH_IN, BRANCH_OUT}:
            return branch  # type: ignore[return-value]
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("search branch classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("search branch classifier unexpected: %s", exc)
    return None
