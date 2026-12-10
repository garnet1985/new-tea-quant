"""search/web_search — 外网检索 / 报价；完成后 → reply。"""

from __future__ import annotations

import re
from typing import Any, ClassVar, Dict, List, Mapping, Tuple

from core.modules.agent.core.infra.loop.invoke import invoke_allowed
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.nav.patterns import is_spot_quote_question
from core.modules.agent.core.tools.tool_catalog import ToolCatalog

CHAIN_REPLY = "search/reply"

# 指代 / 短跟进：本轮字面不够，需上一轮用户话补 query
_DEICTIC_RE = re.compile(
    r"("
    r"(这|那|它|刚才|刚刚|同上).{0,8}(股|票|价|只|支|个)|"
    r"(现在|最新).{0,4}(价|多少|咋样|怎样)|"
    r"股价呢|多少钱|什么价"
    r")"
)


def _last_user_utterance(session_id: str) -> str:
    sid = str(session_id or "").strip()
    if not sid:
        return ""
    try:
        from core.modules.agent.core.infra.memory.session_store import recent_turns

        rows = recent_turns(sid, limit=2)
    except Exception:
        return ""
    for row in reversed(rows or []):
        if str(row.get("role") or "") != "user":
            continue
        text = str(row.get("content") or "").strip()
        if text:
            return text
    return ""


def resolve_web_query(
    text: str,
    *,
    session_id: str = "",
    symbol_hint: str = "",
) -> Tuple[str, str]:
    """本轮 query + 可选票名 hint；短句/指代时并入上一轮用户话。"""
    from core.modules.agent.core.nav.patterns import correction_symbol_hint

    q = str(text or "").strip()
    hint = correction_symbol_hint(q) or str(symbol_hint or "").strip()
    if hint:
        return q, hint
    prior = _last_user_utterance(session_id)
    if not prior or prior == q:
        return q, hint
    needs_prior = bool(_DEICTIC_RE.search(q)) or (
        len(q) <= 12 and is_spot_quote_question(q)
    )
    if not needs_prior:
        return q, hint
    prior_hint = correction_symbol_hint(prior)
    if prior_hint:
        hint = prior_hint
    combined = f"{prior}；{q}".strip("；")
    return combined, hint


class WebSearchChain(ChainStep):
    id: ClassVar[str] = "search/web_search"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["web_search", "read_url", "get_spot_quote"]}

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        path = list(short.get("path") or []) + ["web_search"]
        materials: List[Dict[str, Any]] = list(short.get("web_hits") or [])

        forced = ctx.extras.get("web_hit")
        catalog = ctx.extras.get("catalog")
        if not isinstance(catalog, ToolCatalog):
            catalog = ToolCatalog()

        if forced is not None:
            if isinstance(forced, dict):
                materials.append({"source": "extras", **forced})
            else:
                materials.append({"source": "extras", "text": str(forced)})
        else:
            raw_q = str(ctx.user_text or "").strip()
            q, hint = resolve_web_query(
                raw_q,
                session_id=ctx.session_id,
                symbol_hint=str(short.get("symbol_hint") or "").strip(),
            )
            if hint:
                short["symbol_hint"] = hint
            if is_spot_quote_question(raw_q) or (
                hint and is_spot_quote_question(q)
            ):
                # 有 6 位代码 → 结构化报价；中文名 → 搜「xx 股价」核对
                quote_q = hint or q
                out = invoke_allowed(
                    self,
                    catalog,
                    "get_spot_quote",
                    {"query": quote_q, "symbol": quote_q},
                    short=short,
                )
                res = out.get("result") or {}
                if out.get("ok") and res.get("ok"):
                    materials.append({"source": "spot_quote", "result": res})
                else:
                    search_q = f"{hint or q} 股价".strip()
                    w = invoke_allowed(
                        self,
                        catalog,
                        "web_search",
                        {"query": search_q, "count": 5},
                        short=short,
                    )
                    wres = w.get("result") or {}
                    brief = str(wres.get("brief") or "").strip()
                    if brief:
                        short["web_brief"] = brief
                    for row in wres.get("results") or []:
                        if isinstance(row, dict):
                            materials.append(
                                {
                                    "source": "web",
                                    "title": row.get("title"),
                                    "url": row.get("url") or row.get("link"),
                                    "snippet": (
                                        row.get("snippet")
                                        or row.get("summary")
                                        or ""
                                    )[:400],
                                }
                            )
            else:
                from core.modules.agent.core.intents.search.lang_pref import (
                    filter_hits_for_lang,
                    resolve_reply_lang,
                )

                out = invoke_allowed(
                    self,
                    catalog,
                    "web_search",
                    {"query": q, "count": 8},
                    short=short,
                )
                res = out.get("result") or {}
                brief = str(res.get("brief") or "").strip()
                if brief:
                    short["web_brief"] = brief
                lang = resolve_reply_lang(user_text=raw_q)
                raw_rows: List[Dict[str, Any]] = []
                for row in res.get("results") or res.get("hits") or []:
                    if isinstance(row, dict):
                        raw_rows.append(
                            {
                                "source": "web",
                                "title": row.get("title"),
                                "url": row.get("url") or row.get("link"),
                                "snippet": (
                                    row.get("snippet")
                                    or row.get("summary")
                                    or row.get("text")
                                    or ""
                                )[:400],
                            }
                        )
                materials.extend(
                    filter_hits_for_lang(raw_rows, lang=lang, limit=5)
                )

        patch: Dict[str, Any] = {
            "intent": "search",
            "path": path,
            "web_search": "done",
            "web_hits": materials,
        }
        if short.get("web_brief"):
            patch["web_brief"] = short["web_brief"]

        if short.get("visited"):
            patch["visited"] = short["visited"]

        return StepResult(
            status="continue",
            next=CHAIN_REPLY,
            summary=f"search/web_search hits={len(materials)}",
            short_patch=patch,
            tools_seen=[
                {"tool": v.get("tool"), "ok": v.get("ok")}
                for v in (short.get("visited") or [])
                if isinstance(v, dict)
            ],
        )


TOOL_POLICY = WebSearchChain().tool_policy()
