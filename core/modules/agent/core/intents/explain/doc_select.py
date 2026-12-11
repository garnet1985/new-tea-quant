"""LLM 目录选卡：语义找文档（词面召回的语义补集）。

目录来自 wiki frontmatter SSOT（``NtqKnowledge.wiki_catalog``）。
选中的 path 由 gather 经 ``read_knowledge_doc`` 工具读正文。
无 provider / 失败 → 返回空（gather 退词面召回，与 nav 同构）。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from core.modules.agent.core.infra.llm.prompt_loader import load_prompt

logger = logging.getLogger(__name__)

_MAX_PICKS = 3


def select_documents(
    question: str,
    catalog: List[Dict[str, Any]],
    *,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """返回选中的 wiki 相对 path（≤3）；无 provider / 失败 / 空选 → []。"""
    pid = str(provider_id or "").strip()
    raw_q = str(question or "").strip()
    if not pid or not raw_q or not catalog:
        return []
    from core.modules.agent.core.infra.llm.decision import json_object

    known = {str(entry.get("id") or entry.get("path") or "") for entry in catalog}
    lines: List[str] = []
    for entry in catalog:
        eid = str(entry.get("id") or entry.get("path") or "")
        title = str(entry.get("title") or "")
        summary = str(entry.get("summary") or "")[:80]
        aliases = "、".join(list(entry.get("aliases") or [])[:6])
        lines.append(f"{eid} | {title} | {summary} | {aliases}")
    user = f"用户问题：{raw_q}\n\n目录：\n" + "\n".join(lines)
    try:
        from core.modules.agent.core.infra.llm.complete import (
            complete_result,
            note_ask,
        )
        from core.modules.agent.core.infra.llm.turn_context import get_turn_id
        from core.modules.agent.core.policy.conf import (
            EXPLAIN_SELECT_MAX_TOKENS,
            PRODUCT_PROVIDER_ID,
        )

        extra = None
        if pid == PRODUCT_PROVIDER_ID:
            ntq: Dict[str, Any] = {"phase": "navigate", "intent": "explain_doc_select"}
            turn_id = get_turn_id()
            if turn_id:
                ntq["turn_id"] = turn_id
            extra = {"ntq": ntq}
        messages = [
            {
                "role": "system",
                "content": load_prompt(
                    "intents/explain/prompts/select_doc.md"
                ).rstrip(),
            },
            {"role": "user", "content": user},
        ]
        result = complete_result(
            messages,
            provider_id=pid,
            max_tokens=EXPLAIN_SELECT_MAX_TOKENS,
            temperature=0.0,
            extra_body=extra,
        )
        note_ask(
            billing,
            phase="navigate",
            intent="explain_doc_select",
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
        if not isinstance(payload, dict):
            return []
        picked: List[str] = []
        for value in payload.get("ids") or []:
            path = str(value or "").strip()
            if path in known and path not in picked:
                picked.append(path)
        return picked[:_MAX_PICKS]
    except Exception as exc:
        logger.warning("doc select failed: %s", exc)
        return []