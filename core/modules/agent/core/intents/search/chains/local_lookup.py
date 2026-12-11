"""search/local_lookup — 本机只读探查；不够则去 web_search。"""

from __future__ import annotations

import re
from typing import Any, ClassVar, Dict, List, Mapping, Optional

from core.modules.agent.core.infra.loop.invoke import invoke_allowed
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog

_LOCAL_TOOLS = (
    "list_strategy_summaries",
    "list_data_tables",
    "list_data_sources",
    "list_data_contract_keys",
    "search_knowledge",
    "read_file",
    "list_dir",
    "search_files",
)

CHAIN_DECIDE = "search/decide_enough"


def _market_fact_needs_web(text: str) -> bool:
    from core.modules.agent.core.nav import patterns as P

    raw = str(text or "").strip()
    return bool(
        raw
        and (P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw))
    )


_STRATEGY_LIST_RE = re.compile(r"(有哪些|列出|列表).{0,8}策略|策略.{0,6}(列表|有哪些)", re.I)
_DATA_LIST_RE = re.compile(
    r"(有哪些|列出|有没有).{0,12}(数据|表|源)|本机.{0,8}(数据|日线)|沪深",
    re.I,
)
_VERSION_RE = re.compile(r"版本|version", re.I)


class LocalLookupChain(ChainStep):
    id: ClassVar[str] = "search/local_lookup"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": list(_LOCAL_TOOLS)}

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        path = list(short.get("path") or []) + ["local_lookup"]
        materials: List[Dict[str, Any]] = list(short.get("local_hits") or [])

        forced = ctx.extras.get("local_enough")
        hit = ctx.extras.get("local_hit")

        catalog = ctx.extras.get("catalog")
        if not isinstance(catalog, ToolCatalog):
            catalog = ToolCatalog()

        if forced is None and hit is None:
            materials.extend(self._probe(ctx.user_text, catalog, short))

        if forced is False:
            enough = False
        elif forced is True:
            enough = True
        elif hit is not None:
            enough = bool(hit)
        else:
            # 相关性闸：低分命中不算「本地有了」
            enough = bool(materials) and any(_relevant(m) for m in materials)
            # 日级行情/外网事实：wiki 噪声不得当「本地够了」挡 web
            if enough and _market_fact_needs_web(str(ctx.user_text or "")):
                enough = False

        short_patch: Dict[str, Any] = {
            "intent": "search",
            "path": path,
            "local_enough": enough,
            "local_hits": materials,
        }
        if short.get("visited"):
            short_patch["visited"] = short["visited"]

        return StepResult(
            status="continue",
            next=CHAIN_DECIDE,
            miss=not enough,
            summary=f"search/local_lookup enough={enough} hits={len(materials)}",
            short_patch=short_patch,
            tools_seen=[
                {"tool": v.get("tool"), "ok": v.get("ok")}
                for v in (short.get("visited") or [])
                if isinstance(v, dict)
            ],
        )

    def _probe(
        self, text: str, catalog: ToolCatalog, short: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        q = str(text or "").strip()
        materials: List[Dict[str, Any]] = []

        # 知识库总是探一眼
        sk = invoke_allowed(
            self,
            catalog,
            "search_knowledge",
            {"query": q, "scope": "all"},
            short=short,
        )
        materials.extend(_hits_from_knowledge(sk.get("result")))

        if _STRATEGY_LIST_RE.search(q):
            out = invoke_allowed(
                self, catalog, "list_strategy_summaries", {}, short=short
            )
            materials.extend(_hits_from_list(out.get("result"), kind="strategy"))

        if _DATA_LIST_RE.search(q):
            out = invoke_allowed(
                self, catalog, "list_data_tables", {}, short=short
            )
            materials.extend(_hits_from_list(out.get("result"), kind="data_table"))
            out2 = invoke_allowed(
                self, catalog, "list_data_sources", {}, short=short
            )
            materials.extend(_hits_from_list(out2.get("result"), kind="data_source"))

        if _VERSION_RE.search(q):
            # version 不在本地白名单；靠 knowledge / 外网。此处仅 knowledge 已探。
            pass

        return materials


def _relevant(material: Dict[str, Any]) -> bool:
    """相关性闸：得分制命中须过阈值；确定性清单（策略/数据列表）直接算。"""
    from core.modules.agent.core.policy.conf import KNOWLEDGE_RELEVANCE_MIN_SCORE

    if str(material.get("source") or "") in {
        "strategy",
        "data_table",
        "data_source",
    }:
        return True
    score = material.get("score")
    if score is None:
        return False
    try:
        return int(score) >= KNOWLEDGE_RELEVANCE_MIN_SCORE
    except (TypeError, ValueError):
        return False


def _hits_from_knowledge(result: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not isinstance(result, dict) or not result.get("ok"):
        return []
    hits = result.get("hits") or result.get("wiki", {}).get("hits") or []
    if isinstance(result.get("wiki"), dict) and result.get("index"):
        # scope=all envelope
        wiki_hits = result.get("wiki", {}).get("hits") or []
        index_hits = result.get("index", {}).get("hits") or []
        out: List[Dict[str, Any]] = []
        for h in wiki_hits:
            if isinstance(h, dict):
                out.append(
                    {
                        "source": "wiki",
                        "path": h.get("path"),
                        "text": (h.get("text") or h.get("heading") or "")[:400],
                        "score": h.get("score"),
                    }
                )
        for h in index_hits:
            if isinstance(h, dict):
                out.append(
                    {
                        "source": "index",
                        "title": h.get("title"),
                        "text": (h.get("note") or h.get("wiki") or "")[:400],
                        "score": h.get("score"),
                    }
                )
        return out
    out = []
    for h in hits:
        if isinstance(h, dict):
            out.append(
                {
                    "source": "wiki",
                    "path": h.get("path"),
                    "text": (h.get("text") or h.get("heading") or "")[:400],
                    "score": h.get("score"),
                }
            )
    return out


def _hits_from_list(
    result: Optional[Dict[str, Any]], *, kind: str
) -> List[Dict[str, Any]]:
    if not isinstance(result, dict) or not result.get("ok", True):
        return []
    items = (
        result.get("summaries")
        or result.get("tables")
        or result.get("sources")
        or result.get("items")
        or result.get("keys")
        or []
    )
    if not isinstance(items, list) or not items:
        # 有 ok 但空列表 → 仍算「探过」，不算材料
        return []
    out: List[Dict[str, Any]] = []
    for item in items[:8]:
        if isinstance(item, dict):
            out.append({"source": kind, "item": item})
        else:
            out.append({"source": kind, "item": {"name": str(item)}})
    return out


TOOL_POLICY = LocalLookupChain().tool_policy()
