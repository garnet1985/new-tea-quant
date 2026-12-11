"""web_search：优先 NTQ 远端 knowledge_brief；否则本机 deepseek Search。"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from core.infra.ai import AiChannel
from core.infra.utils import Utils
from core.modules.agent.core.policy.conf import (
    WEB_SEARCH_COUNT_DEFAULT,
    WEB_SEARCH_COUNT_MAX,
    WEB_SEARCH_PROVIDER_ID,
    WEB_SEARCH_TIMEOUT_SECONDS,
    WEB_SEARCH_URL,
)

_USER_AGENT = "NTQ-agent-web-search/0.1.0"


def web_search(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """按 query 搜索网页；返回简报/标题摘要/链接，不作荐股。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"query", "count"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "error": "query 不能为空"}
    query = query.strip()
    if len(query) > 128:
        return {"ok": False, "error": "query 最多 128 个字符"}

    count = args.get("count", WEB_SEARCH_COUNT_DEFAULT)
    if isinstance(count, bool) or not isinstance(count, int):
        return {"ok": False, "error": "count 须为整数"}
    if count < 1 or count > WEB_SEARCH_COUNT_MAX:
        return {
            "ok": False,
            "error": f"count 须在 1～{WEB_SEARCH_COUNT_MAX}",
        }

    lang = _reply_lang(query)
    remote = _via_member_knowledge_brief(query, count, lang=lang)
    if remote is not None:
        return remote

    return _via_local_deepseek(query, count, lang=lang)


def _reply_lang(query: str) -> str:
    try:
        from core.modules.agent.core.intents.search.lang_pref import resolve_reply_lang

        return resolve_reply_lang(user_text=query)
    except Exception:
        return "zh_hans"


def _filter_results(
    rows: List[Dict[str, Any]], *, lang: str, limit: int
) -> List[Dict[str, Any]]:
    try:
        from core.modules.agent.core.intents.search.lang_pref import filter_hits_for_lang

        return filter_hits_for_lang(rows, lang=lang, limit=limit)
    except Exception:
        return rows[:limit]


def _via_member_knowledge_brief(
    query: str, count: int, *, lang: str = "zh_hans"
) -> Optional[Dict[str, Any]]:
    """会员通道：一次远端 knowledge_brief（搜+总结）。无凭证则 None。"""
    try:
        from core.infra.ai.contracts import AiError
        from core.modules.agent.core.infra.llm.complete import (
            accumulate_billing,
        )
        from core.modules.agent.core.infra.llm.llm_trace import note_llm_step
        from core.modules.agent.core.infra.llm.turn_context import (
            get_billing,
            get_turn_id,
        )
        from core.modules.agent.core.intents.search.lang_pref import prefers_cjk
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.ai import member_channel
    except ImportError:
        return None
    if not ntq_enabled() or not member_channel.member_token():
        return None
    content = query
    if prefers_cjk(lang):
        content = (
            f"{query}\n\n"
            "请用简体中文写简报；引用优先中文财经来源，"
            "不要混入阿拉伯语/其它异语页面摘要。"
        )
    messages = [{"role": "user", "content": content}]
    ntq_body: Dict[str, Any] = {"phase": "act", "intent": "knowledge_brief"}
    turn_id = get_turn_id()
    if turn_id:
        ntq_body["turn_id"] = turn_id
    try:
        result = member_channel.complete(
            messages,
            max_tokens=1200,
            temperature=0.2,
            timeout_seconds=float(WEB_SEARCH_TIMEOUT_SECONDS) + 25.0,
            extra_body={"ntq": ntq_body},
        )
    except AiError as exc:
        return {"ok": False, "via": "ntq", "error": str(exc)}

    brief = str(result.reply or "").strip()
    ntq = result.ntq if isinstance(result.ntq, dict) else {}
    billing = get_billing()
    if billing is not None:
        accumulate_billing(billing, ntq)
        note_llm_step(
            billing,
            phase="act",
            intent="knowledge_brief",
            messages=messages,
            reply=brief,
            usage=result.usage if isinstance(result.usage, dict) else None,
            ntq=ntq,
            model=str(result.model or ""),
            provider_id=str(result.provider_id or "ntq"),
        )
    knowledge = ntq.get("knowledge") if isinstance(ntq.get("knowledge"), dict) else {}
    citations = knowledge.get("citations") if isinstance(knowledge.get("citations"), list) else []
    results: List[Dict[str, Any]] = []
    for item in citations:
        if not isinstance(item, dict):
            continue
        results.append(
            {
                "title": str(item.get("title") or ""),
                "url": str(item.get("url") or ""),
                "snippet": str(item.get("snippet") or ""),
                "summary": str(item.get("summary") or "")[:800],
            }
        )
    results = _filter_results(results, lang=lang, limit=count)
    if not brief and not results:
        return {"ok": False, "via": "ntq", "error": "远端未返回简报"}
    return {
        "ok": True,
        "via": "ntq",
        "query": query,
        "brief": brief,
        "count": len(results),
        "results": results,
        "note": (
            "简报来自 NTQ 远端（已搜网并总结）。"
            "只作事实与背景参考；对用户可不强制贴链接；禁止据此荐股、预测涨跌或编造未出现的报价。"
        ),
    }



def _via_local_deepseek(
    query: str, count: int, *, lang: str = "zh_hans"
) -> Dict[str, Any]:
    api_key = AiChannel.load_api_key(WEB_SEARCH_PROVIDER_ID)
    if not api_key:
        return {
            "ok": False,
            "error": (
                "网页搜索需要会员通道（Provider=ntq 且已装载凭证），"
                f"或本机配置 {WEB_SEARCH_PROVIDER_ID} API Key（设置 → AI 助理）。"
            ),
        }

    # 多取一些再按语言滤，避免异语页占满名额
    fetch_n = min(max(count * 2, count), WEB_SEARCH_COUNT_MAX)
    payload = {
        "query": query,
        "count": fetch_n,
        "ori_question": query[:128],
        "need_content": False,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        WEB_SEARCH_URL,
        data=body,
        headers={
            "User-Agent": _USER_AGENT,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with Utils.net.urlopen_https(
            request, timeout=float(WEB_SEARCH_TIMEOUT_SECONDS)
        ) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            detail = ""
        return {
            "ok": False,
            "via": "local_deepseek",
            "error": f"搜索服务 HTTP {exc.code}"
            + (f"：{detail}" if detail else ""),
        }
    except urllib.error.URLError as exc:
        return {
            "ok": False,
            "via": "local_deepseek",
            "error": f"无法连接搜索服务：{exc.reason}",
        }
    except TimeoutError:
        return {"ok": False, "via": "local_deepseek", "error": "搜索请求超时"}
    except Exception as exc:
        return {"ok": False, "via": "local_deepseek", "error": f"搜索失败：{exc}"}

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {"ok": False, "via": "local_deepseek", "error": "搜索响应无法解析"}
    rows = data.get("results") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return {"ok": False, "via": "local_deepseek", "error": "搜索响应格式异常"}

    results: List[Dict[str, Any]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        results.append(
            {
                "title": str(item.get("title") or ""),
                "url": str(item.get("url") or ""),
                "snippet": str(item.get("snippet") or ""),
                "summary": str(item.get("summary") or "")[:800],
                "site_name": item.get("site_name"),
                "date": item.get("date"),
                "authority": item.get("authority"),
                "rerank_score": item.get("rerank_score"),
            }
        )
    results = _filter_results(results, lang=lang, limit=count)
    return {
        "ok": True,
        "via": "local_deepseek",
        "query": query,
        "count": len(results),
        "results": results,
        "note": (
            "只作事实与背景参考；对用户可不强制贴链接；禁止据此荐股、预测涨跌或编造未出现的报价。"
        ),
    }

