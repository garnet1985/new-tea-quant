"""explain 二级：external | concept | report | code。

概念与原理合并为 concept。external / 本地不够时借 search 兜底。
"""

from __future__ import annotations

import re
from typing import Any, Dict, Literal, Optional

from core.modules.agent.core.intents.explain.patterns import (
    is_architecture_question,
)
from core.modules.agent.core.nav import patterns as P

ExplainBranch = Literal["external", "concept", "report", "code"]

BRANCH_EXTERNAL = "external"
BRANCH_CONCEPT = "concept"
BRANCH_REPORT = "report"
BRANCH_CODE = "code"

# 本机产物：报告 / 回测 / 扫描结果 / 中间层数据
_REPORT_RE = re.compile(
    r"("
    r"回测报告|扫描报告|归因报告|执行报告|"
    r"读(一下|读)?(这份|这个)?报告|"
    r"(这份|这个|上次|刚才).{0,8}(报告|回测|扫描|归因)|"
    r"报告里|"
    r"中间(数据|结果|层)|"
    r"枚举结果|机会数|资金曲线|回撤|"
    r"read_report|execution_report"
    r")",
    re.IGNORECASE,
)

# 代码 / 调用链 / API 实现（core 只读；userspace 可读可改但不在 explain 写）
_CODE_RE = re.compile(
    r"("
    r"调用链|call\s*chain|追踪.{0,6}(调用|代码)|"
    r"(这段|这个|那个).{0,12}(代码|函数|实现|源码)|"
    r"(读|看|讲).{0,8}(一下)?.{0,8}(源码|代码|实现)|"
    r"(怎么|如何).{0,8}(实现|调用)|"
    r"API\s*(文档|怎么用|签名)|"
    r"\b[a-z_][a-z0-9_]{2,}\s*\(|"  # 函数名(
    r"\.py\b|源码里|代码里"
    r")",
    re.IGNORECASE,
)


def is_report_question(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _REPORT_RE.search(raw))


def is_code_question(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _CODE_RE.search(raw))


def is_external_question(text: str) -> bool:
    """app 外事实：新闻/宏观/现价等——借 search 兜底。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if is_report_question(raw) or is_code_question(raw):
        return False
    if is_architecture_question(raw) or P.is_manual_question(raw):
        return False
    if P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw):
        return True
    return False


def classify_branch_regex(text: str) -> ExplainBranch:
    raw = str(text or "").strip()
    if is_report_question(raw):
        return BRANCH_REPORT
    if is_code_question(raw):
        return BRANCH_CODE
    if is_external_question(raw):
        return BRANCH_EXTERNAL
    return BRANCH_CONCEPT


def classify_branch(
    text: str,
    *,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> ExplainBranch:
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
) -> Optional[ExplainBranch]:
    import json
    import logging

    from core.modules.agent.contracts import AgentError
    from core.modules.agent.core.infra.llm.complete import (
        accumulate_billing,
        complete_result,
        note_ask,
    )
    from core.modules.agent.core.infra.llm.decision import json_object
    from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
    from core.modules.agent.core.infra.llm.turn_context import get_turn_id
    from core.modules.agent.core.nav.router import nav_user_with_memory
    from core.modules.agent.core.policy.conf import (
        CLASSIFIER_MAX_TOKENS_LIGHT,
        CLASSIFIER_TEMPERATURE,
        PRODUCT_PROVIDER_ID,
    )

    logger = logging.getLogger(__name__)
    raw = str(text or "").strip()
    if not raw:
        return None
    allowed = {BRANCH_EXTERNAL, BRANCH_CONCEPT, BRANCH_REPORT, BRANCH_CODE}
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
        messages = [
            {
                "role": "system",
                "content": load_prompt("nav/prompts/explain_branch.md").rstrip(),
            },
            {"role": "user", "content": nav_user_with_memory(raw, session_id)},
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
            intent="explain_branch",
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
        if branch in allowed:
            return branch  # type: ignore[return-value]
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("explain branch classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("explain branch classifier unexpected: %s", exc)
    return None
