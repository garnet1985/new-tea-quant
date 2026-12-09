"""介绍者入口：架构讲解（白名单文档）或一般产品问答（wiki + 只读工具）。"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from core.modules.agent_legacy.core.code.conf.conf import (
    EXPLAIN_ARCH_MAX_TOKENS,
    EXPLAIN_MAX_STEPS,
)
from core.modules.agent_legacy.core.code.executor.explain.docs import load_allowlisted_docs
from core.modules.agent_legacy.core.code.executor.explain.prompt import (
    WIKI_READ_TOOLS,
    arch_system_prompt,
    wiki_system_prompt,
)
from core.modules.agent_legacy.core.code.executor.shared.complete import ask
from core.modules.agent_legacy.core.code.executor.shared.decision import (
    decision,
    json_object,
    usable_reply,
)
from core.modules.agent_legacy.core.code.executor.shared.json_safe import dumps_json
from core.modules.agent_legacy.core.code.reply.present import record_tool_seen
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import (
    load_nudge,
    load_prompt,
    load_reply,
)
from core.modules.agent_legacy.core.code.executor.shared.use_tool import use_tool
from core.modules.agent_legacy.core.code.nav import patterns as nav_patterns
from core.modules.agent_legacy.core.code.context.context_pack import (
    clip_tool_result_content,
    compact_working_messages,
)
from core.modules.agent_legacy.core.code.memory.session_store import update_state_from_tool
from core.modules.agent_legacy.core.code.tools.general.fs_read_cache import clear_fs_read_cache
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog

logger = logging.getLogger(__name__)


def run_architecture(
    text: str,
    *,
    memory: List[Dict[str, str]],
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """架构路径：注入 arch 白名单，ask 模型作答，不 handoff。"""
    docs = load_allowlisted_docs("docs_arch.allowlist") or load_reply("docs_unavailable")
    user = load_prompt(
        "specific/explain/arch_user.md",
        variables={"question": text, "docs": docs},
    ).rstrip()
    messages: List[Dict[str, str]] = [
        {"role": "system", "content": arch_system_prompt()},
        *memory,
        {"role": "user", "content": user},
    ]
    raw = ask(
        messages,
        provider_id=provider_id,
        ntq_phase="act",
        ntq_intent="explain_arch",
        billing=billing,
        max_tokens=EXPLAIN_ARCH_MAX_TOKENS,
    )
    reply = usable_reply(raw)
    if reply and nav_patterns.has_brand_leak(reply):
        reply = load_reply("arch_brand_prefix") + "\n\n" + reply
    if not reply:
        reply = load_reply("arch_unavailable")
    return {"reply": reply, "handoff": False, "tools_seen": []}


def run_wiki(
    catalog: ToolCatalog,
    text: str,
    *,
    memory: List[Dict[str, str]],
    provider_id: str,
    session_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """产品疑问：按路径查找；步数用尽则坦诚收束，不盲目 handoff。"""
    clear_fs_read_cache()
    docs = load_allowlisted_docs("docs_wiki.allowlist")
    want_quote = nav_patterns.is_spot_quote_question(text)
    messages: List[Dict[str, str]] = [
        {
            "role": "system",
            "content": wiki_system_prompt(catalog, docs_excerpt=docs),
        },
        *memory,
        {"role": "user", "content": text},
    ]
    if want_quote:
        messages.append(
            {"role": "user", "content": load_nudge("explain", "spot_quote")}
        )
    tools_seen: List[Dict[str, Any]] = []
    for step in range(EXPLAIN_MAX_STEPS):
        messages = compact_working_messages(messages)
        raw = ask(
            messages,
            provider_id=provider_id,
            ntq_phase="act",
            ntq_intent="explain",
            billing=billing,
        )
        payload = json_object(raw)
        if isinstance(payload, dict) and str(
            payload.get("handoff") or ""
        ).strip().lower() in {"work", "true", "1"}:
            return {"handoff": True, "tools_seen": tools_seen}
        chosen = decision(raw, set(WIKI_READ_TOOLS))
        tool = str(chosen.get("tool") or "").strip()
        if tool:
            if want_quote and tool == "list_strategy_summaries":
                logger.warning("explain blocked list_strategy_summaries on spot quote")
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                messages.append(
                    {"role": "user", "content": load_nudge("explain", "spot_quote")}
                )
                continue
            if tool not in WIKI_READ_TOOLS:
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                messages.append(
                    {"role": "user", "content": load_nudge("explain", "keep_searching")}
                )
                continue
            result = use_tool(catalog, tool, chosen.get("arguments") or {})
            record_tool_seen(tools_seen, tool, result)
            update_state_from_tool(result, session_id)
            tool_body = clip_tool_result_content(
                "工具结果：\n" + dumps_json(result)
            )
            messages.append({"role": "assistant", "content": raw.strip()})
            messages.append({"role": "user", "content": tool_body})
            if _tool_insufficient(result) and step + 1 < EXPLAIN_MAX_STEPS:
                messages.append(
                    {"role": "user", "content": load_nudge("explain", "keep_searching")}
                )
            continue
        reply = usable_reply(chosen.get("reply"))
        if reply and nav_patterns.has_brand_leak(reply):
            logger.warning("explain reply rejected for brand leak")
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {"role": "user", "content": load_nudge("explain", "brand_leak")}
            )
            continue
        if reply and nav_patterns.looks_like_identity_dump(reply):
            logger.warning("explain reply rejected for identity dump")
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {"role": "user", "content": load_nudge("explain", "identity_dump")}
            )
            continue
        if reply and want_quote and _looks_like_strategy_list_instead_of_quote(reply):
            logger.warning("explain reply rejected: strategy list on spot quote")
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {"role": "user", "content": load_nudge("explain", "spot_quote")}
            )
            continue
        if reply and nav_patterns.FABRICATED_STRATEGY_RE.search(reply):
            logger.warning("explain reply rejected for fabricated strategy labels")
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {"role": "user", "content": load_nudge("explain", "fabricated_strategy")}
            )
            continue
        if reply:
            return {"reply": reply, "handoff": False, "tools_seen": tools_seen}
        messages.append({"role": "assistant", "content": raw.strip() or "{}"})
        messages.append(
            {"role": "user", "content": load_nudge("explain", "empty_reply")}
        )
        continue
    return _exhaust_reply(
        messages,
        tools_seen=tools_seen,
        provider_id=provider_id,
        billing=billing,
    )


def _looks_like_strategy_list_instead_of_quote(reply: str) -> bool:
    """问股价却甩本机策略列表 /「推荐哪个」拒答。"""
    raw = str(reply or "")
    if not raw:
        return False
    if "本机现有策略" in raw or "本机现在有哪些策略" in raw:
        return True
    if "推荐哪个" in raw and ("策略" in raw or "演示" in raw):
        return True
    if raw.count("演示") >= 3 and "股价" not in raw and "现价" not in raw:
        return True
    return False


def _tool_insufficient(result: Any) -> bool:
    if not isinstance(result, dict):
        return True
    if result.get("ok") is False:
        return True
    if result.get("error"):
        return True
    # settings 字段核验：不在/已迁出 → 还要去模块文档或 wiki 找真正 SSOT
    if result.get("in_settings") is False:
        return True
    return False


def _exhaust_reply(
    messages: List[Dict[str, str]],
    *,
    tools_seen: List[Dict[str, Any]],
    provider_id: str,
    billing: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """步数用尽：再要一次坦诚 reply；仍空则用固定兜底，不 handoff。"""
    messages = compact_working_messages(messages)
    messages.append(
        {"role": "user", "content": load_nudge("explain", "search_exhausted")}
    )
    raw = ask(
        messages,
        provider_id=provider_id,
        ntq_phase="act",
        ntq_intent="explain",
        billing=billing,
    )
    chosen = decision(raw, set())
    reply = usable_reply(chosen.get("reply"))
    if reply and not nav_patterns.has_brand_leak(reply):
        if not nav_patterns.FABRICATED_STRATEGY_RE.search(reply):
            return {"reply": reply, "handoff": False, "tools_seen": tools_seen}
    return {
        "reply": load_reply("explain_exhausted").strip(),
        "handoff": False,
        "tools_seen": tools_seen,
    }
