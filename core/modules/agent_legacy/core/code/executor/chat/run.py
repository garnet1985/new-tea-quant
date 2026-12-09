"""闲聊：轻量模型陪聊；可 web_search/read_url；打招呼才提擅长。"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, FrozenSet, List, Optional

from core.modules.agent_legacy.core.code.conf.conf import (
    ASK_DEFAULT_MAX_TOKENS,
    EXPLAIN_MAX_STEPS,
    PRODUCT_PROVIDER_ID,
)
from core.modules.agent_legacy.core.code.context.context_pack import (
    clip_tool_result_content,
    compact_working_messages,
)
from core.modules.agent_legacy.core.code.executor.shared.complete import ask
from core.modules.agent_legacy.core.code.executor.shared.decision import (
    decision,
    usable_reply,
)
from core.modules.agent_legacy.core.code.executor.shared.json_safe import dumps_json
from core.modules.agent_legacy.core.code.executor.shared.prompt_common import (
    param_text,
    product_identity_text,
)
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import (
    load_prompt,
    load_reply,
)
from core.modules.agent_legacy.core.code.executor.shared.use_tool import use_tool
from core.modules.agent_legacy.core.code.nav import patterns as nav_patterns
from core.modules.agent_legacy.core.code.reply.finalize import PRODUCT_DISCLAIMER
from core.modules.agent_legacy.core.code.reply.present import record_tool_seen
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog

CHAT_TOOLS: FrozenSet[str] = frozenset({"web_search", "read_url"})
_DISC_TAIL_RE = re.compile(
    r"(?:\n+\s*)?(?:新茶提供的仅仅是参考建议[\s\S]*?负责[哦喔]?[。.]?"
    r"|以上仅为研究思路[\s\S]*?新茶不对结果负责[。.]?)\s*$"
)


def run(
    text: str,
    *,
    catalog: Optional[ToolCatalog] = None,
    memory: Optional[List[Dict[str, str]]] = None,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> str:
    question = str(text or "").strip() or "你好"
    pid = str(provider_id or "").strip() or PRODUCT_PROVIDER_ID
    greet = nav_patterns.is_greeting(question)
    system = load_prompt(
        "specific/chat/system.md",
        variables={
            "identity": product_identity_text(include_can_do=False),
            "tools": _tools_blurb(catalog),
        },
    ).rstrip()
    if greet:
        system += (
            "\n\n本轮用户像是打招呼/无意：开头用一两句点明擅长即可，然后自然接话。"
        )
    else:
        system += "\n\n本轮已有明确话题：直接回答，不要再自我介绍擅长什么。"

    messages: List[Dict[str, str]] = [{"role": "system", "content": system}]
    for row in memory or ():
        if isinstance(row, dict) and row.get("role") and row.get("content") is not None:
            messages.append(
                {"role": str(row["role"]), "content": str(row["content"])}
            )
    messages.append({"role": "user", "content": question})

    names = set(CHAT_TOOLS)
    steps = min(4, int(EXPLAIN_MAX_STEPS))
    for _ in range(steps):
        messages = compact_working_messages(messages)
        raw = ask(
            messages,
            provider_id=pid,
            max_tokens=min(ASK_DEFAULT_MAX_TOKENS, 1024),
            ntq_phase="act" if pid == PRODUCT_PROVIDER_ID else "",
            ntq_intent="chat" if pid == PRODUCT_PROVIDER_ID else None,
            billing=billing,
        )
        chosen = decision(raw, names)
        tool = str(chosen.get("tool") or "").strip()
        if tool and catalog is not None and tool in names:
            result = use_tool(catalog, tool, chosen.get("arguments") or {})
            record_tool_seen([], tool, result)
            tool_body = clip_tool_result_content(
                "工具结果：\n" + dumps_json(result)
            )
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append({"role": "user", "content": tool_body})
            continue
        reply = usable_reply(chosen.get("reply") or raw)
        if reply and nav_patterns.looks_like_identity_dump(reply):
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "不要背能力清单或身份说明书。有话题就直接聊；"
                        "需要新闻再用工具。只输出自然语言或一行工具 JSON。"
                    ),
                }
            )
            continue
        if reply:
            return _strip_disclaimer(reply)
        messages.append({"role": "assistant", "content": raw.strip() or "{}"})
        messages.append(
            {
                "role": "user",
                "content": "请直接用自然语言回答用户，不要输出空内容。",
            }
        )
    return load_reply("chat").strip()


def _tools_blurb(catalog: Optional[ToolCatalog]) -> str:
    if catalog is None:
        return "（本轮无工具）"
    lines: List[str] = []
    for spec in catalog.list_tools():
        if spec.name not in CHAT_TOOLS or not spec.implemented:
            continue
        lines.append(
            f"- {spec.name}：{spec.description} 参数：{param_text(spec.parameters)}"
        )
    return "\n".join(lines) if lines else "（本轮无工具）"


def _strip_disclaimer(text: str) -> str:
    raw = str(text or "").strip()
    if PRODUCT_DISCLAIMER in raw:
        raw = raw.replace(PRODUCT_DISCLAIMER, "\n")
    raw = _DISC_TAIL_RE.sub("", raw)
    return re.sub(r"\n{3,}", "\n\n", raw).strip()
