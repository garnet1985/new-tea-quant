"""explain gather：本地材料（wiki / 报告 / 代码只读）。"""

from __future__ import annotations

import re
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from core.modules.agent.core.infra.loop.invoke import invoke_allowed
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog

_WIKI_TOOLS: Tuple[str, ...] = (
    "search_knowledge",
    "list_dir",
    "read_file",
    "search_files",
)
_REPORT_TOOLS: Tuple[str, ...] = _WIKI_TOOLS + (
    "read_report",
    "list_strategy_summaries",
    "list_tag_summaries",
)
_CODE_TOOLS: Tuple[str, ...] = (
    "search_knowledge",
    "list_dir",
    "search_files",
    "read_file",
)

_MODULE_DOC_RE = re.compile(
    r"模块\s*[`']?([a-zA-Z_][\w.]*)[`']?.*?USER_GUIDE|"
    r"root\s*=\s*module_doc|"
    r"modules\.([a-zA-Z_][\w]*)",
    re.I | re.S,
)


class _GatherBase(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    decide_next: ClassVar[str]
    tools: ClassVar[Sequence[str]]
    mode: ClassVar[str] = "concept"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": list(self.tools)}

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        path = list(short.get("path") or []) + [self.id.split("/", 1)[-1]]
        materials: List[Dict[str, Any]] = list(short.get("explain_hits") or [])

        forced = ctx.extras.get("wiki_enough")
        hit = ctx.extras.get("wiki_hit")
        catalog = ctx.extras.get("catalog")
        if not isinstance(catalog, ToolCatalog):
            catalog = ToolCatalog()

        if forced is None and hit is None:
            materials.extend(self._probe(ctx, catalog, short))

        if forced is False:
            enough = False
        elif forced is True:
            enough = True
        elif hit is not None:
            enough = bool(hit)
        else:
            # 底线：零命中或全低分（不相干）都不算「找到了」→ miss 走 call search / 诚实收束
            enough = bool(materials) and any(_relevant(m) for m in materials)

        patch: Dict[str, Any] = {
            "intent": "explain",
            "path": path,
            "wiki_enough": enough,
            "explain_hits": materials,
            "explain_mode": self.mode,
        }
        if short.get("visited"):
            patch["visited"] = short["visited"]

        return StepResult(
            status="continue",
            next=self.decide_next,
            miss=not enough,
            summary=f"{self.id} enough={enough} hits={len(materials)}",
            short_patch=patch,
            tools_seen=[
                {"tool": v.get("tool"), "ok": v.get("ok")}
                for v in (short.get("visited") or [])
                if isinstance(v, dict)
            ],
        )

    def _probe(
        self,
        ctx: StepContext,
        catalog: ToolCatalog,
        short: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        q = str(ctx.user_text or "").strip()
        materials: List[Dict[str, Any]] = []

        sk = invoke_allowed(
            self,
            catalog,
            "search_knowledge",
            {"query": q, "scope": "all"},
            short=short,
        )
        materials.extend(_knowledge_hits(sk.get("result")))

        # 薄入口提到模块 USER_GUIDE → 再读 module_doc
        for hit in list(materials)[:3]:
            blob = f"{hit.get('text') or ''} {hit.get('path') or ''}"
            mod = _module_from_blob(blob)
            if not mod:
                continue
            doc = invoke_allowed(
                self,
                catalog,
                "read_file",
                {
                    "root": "module_doc",
                    "module": mod,
                    "path": "USER_GUIDE.md",
                },
                short=short,
            )
            res = doc.get("result") or {}
            body = res.get("content") or res.get("text") or ""
            if doc.get("ok") and body:
                materials.append(
                    {
                        "source": "module_doc",
                        "module": mod,
                        "path": f"{mod}/docs/USER_GUIDE.md",
                        "text": str(body)[:1200],
                    }
                )

        if self.mode == "report":
            materials.extend(self._probe_report(ctx, catalog, short))

        if self.mode == "code":
            sf = invoke_allowed(
                self,
                catalog,
                "search_files",
                {"root": "core", "query": q[:120]},
                short=short,
            )
            res = sf.get("result") or {}
            for row in res.get("hits") or res.get("matches") or []:
                if isinstance(row, dict):
                    snippet = row.get("text") or row.get("snippet") or row.get("line")
                    materials.append(
                        {
                            "source": "code",
                            "path": row.get("path"),
                            "text": str(snippet or "")[:240],
                        }
                    )

        return materials

    def _probe_report(
        self,
        ctx: StepContext,
        catalog: ToolCatalog,
        short: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        summaries = invoke_allowed(
            self, catalog, "list_strategy_summaries", {}, short=short
        )
        res = summaries.get("result") or {}
        items = res.get("summaries") or res.get("items") or []
        strategy_key = str(ctx.extras.get("strategy_key") or "").strip()
        if not strategy_key and ctx.session_id:
            try:
                from core.modules.agent.core.infra.memory.task_memory import (
                    get_task,
                )

                task = get_task(ctx.session_id) or {}
                binding = (
                    task.get("binding")
                    if isinstance(task.get("binding"), dict)
                    else {}
                )
                strategy_key = str(binding.get("strategy_key") or "").strip()
            except Exception:
                strategy_key = ""
        if not strategy_key and items and isinstance(items[0], dict):
            strategy_key = str(
                items[0].get("key") or items[0].get("name") or ""
            ).strip()
        if strategy_key and "read_report" in self.tools:
            report = invoke_allowed(
                self,
                catalog,
                "read_report",
                {"kind": "execution", "key": strategy_key},
                short=short,
            )
            r = report.get("result") or {}
            if report.get("ok"):
                out.append(
                    {
                        "source": "report",
                        "strategy": strategy_key,
                        "text": str(
                            r.get("summary") or r.get("text") or r
                        )[:1200],
                    }
                )
        return out


def _relevant(material: Dict[str, Any]) -> bool:
    """材料相关性闸：得分制命中须过阈值；确定性来源（模块文档/报告/代码）直接算。"""
    from core.modules.agent.core.policy.conf import KNOWLEDGE_RELEVANCE_MIN_SCORE

    if str(material.get("source") or "") in {"module_doc", "report", "code"}:
        return True
    score = material.get("score")
    if score is None:
        return False
    try:
        return int(score) >= KNOWLEDGE_RELEVANCE_MIN_SCORE
    except (TypeError, ValueError):
        return False


def _knowledge_hits(result: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not isinstance(result, dict) or not result.get("ok"):
        return []
    out: List[Dict[str, Any]] = []
    wiki = result.get("wiki") if isinstance(result.get("wiki"), dict) else None
    hits = (wiki or {}).get("hits") if wiki else result.get("hits")
    for h in hits or []:
        if isinstance(h, dict):
            out.append(
                {
                    "source": "wiki",
                    "path": h.get("path"),
                    "text": (h.get("text") or h.get("heading") or "")[:500],
                    "score": h.get("score"),
                }
            )
    index = result.get("index") if isinstance(result.get("index"), dict) else None
    for h in (index or {}).get("hits") or []:
        if isinstance(h, dict):
            out.append(
                {
                    "source": "index",
                    "title": h.get("title"),
                    "text": (h.get("note") or h.get("wiki") or "")[:500],
                    "score": h.get("score"),
                }
            )
    return out


def _module_from_blob(blob: str) -> str:
    m = _MODULE_DOC_RE.search(blob or "")
    if not m:
        return ""
    return str(m.group(1) or m.group(2) or "").strip().split(".")[-1]


class ExplainGatherConceptChain(_GatherBase):
    id: ClassVar[str] = "explain/gather_concept"
    decide_next: ClassVar[str] = "explain/decide_concept"
    tools: ClassVar[Sequence[str]] = _WIKI_TOOLS
    mode: ClassVar[str] = "concept"


class ExplainGatherReportChain(_GatherBase):
    id: ClassVar[str] = "explain/gather_report"
    decide_next: ClassVar[str] = "explain/decide_report"
    tools: ClassVar[Sequence[str]] = _REPORT_TOOLS
    mode: ClassVar[str] = "report"


class ExplainGatherCodeChain(_GatherBase):
    id: ClassVar[str] = "explain/gather_code"
    decide_next: ClassVar[str] = "explain/decide_code"
    tools: ClassVar[Sequence[str]] = _CODE_TOOLS
    mode: ClassVar[str] = "code"
