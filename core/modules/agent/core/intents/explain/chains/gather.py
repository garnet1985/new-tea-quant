"""explain gather：本地材料（wiki / 报告 / 代码只读）。

材料来源：LLM 目录选卡正文（含 canonical 薄入口自动解引用到模块 SSOT 文档）
+ 词面检索候选（无 provider 降级）；报告 / 代码支路另读本机产物。
"""

from __future__ import annotations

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
    "read_knowledge_doc",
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
    "read_knowledge_doc",
    "list_dir",
    "search_files",
    "read_file",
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
            "explain_hits": _ranked(materials),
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

    def _select_docs(
        self, ctx: StepContext, short: Dict[str, Any]
    ) -> List[str]:
        """LLM 目录选卡；无 provider / 失败 / 空选 → []（词面召回兜底）。"""
        pid = str(ctx.provider_id or "").strip()
        if not pid:
            return []
        try:
            from core.modules.agent.core.intents.explain.doc_select import (
                select_documents,
            )
            from core.modules.agent.core.tools.general.knowledge_search_tool import (
                wiki_catalog,
            )

            return select_documents(
                str(ctx.user_text or ""),
                wiki_catalog(),
                provider_id=pid,
                billing=ctx.billing if isinstance(ctx.billing, dict) else None,
            )
        except Exception:
            return []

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

        # LLM 目录选卡（语义找文档）：选中即读整页正文；词面召回为降级兜底。
        # 词面已有精确子串命中（≥100）时短路——标识符/原句命中不必再问模型。
        lexical_exact = any(
            (m.get("score") or 0) >= 100 for m in materials if isinstance(m, dict)
        )
        if lexical_exact:
            picked: List[str] = []
        else:
            picked = self._select_docs(ctx, short)
        for rel in picked:
            doc = invoke_allowed(
                self,
                catalog,
                "read_knowledge_doc",
                {"path": rel},
                short=short,
            )
            res = doc.get("result") or {}
            body = res.get("content") or ""
            if doc.get("ok") and body:
                # 薄入口 → canonical 指针自动解引用（一跳，不递归）：
                # 真正文（模块 SSOT）进材料，模型从不见指针
                resolved_texts: List[str] = []
                for pointer in list(res.get("canonical_docs") or [])[:2]:
                    mod, _, doc_path = str(pointer).partition(":")
                    if not mod or not doc_path:
                        continue
                    mdoc = invoke_allowed(
                        self,
                        catalog,
                        "read_file",
                        {"root": "module_doc", "module": mod, "path": doc_path},
                        short=short,
                    )
                    mres = mdoc.get("result") or {}
                    mbody = mres.get("content") or ""
                    if mdoc.get("ok") and mbody:
                        resolved_texts.append(str(mbody)[:2400])
                        materials.append(
                            {
                                "source": "module_doc",
                                "module": mod,
                                "path": f"{mod}/{doc_path}",
                                "text": str(mbody)[:2400],
                            }
                        )
                # 解引用成功后，薄壳正文只当来源标注（前 400 字），不占合成窗口主体
                cap = 400 if resolved_texts else 1600
                materials.append(
                    {
                        "source": "wiki_doc",
                        "path": rel,
                        "text": str(body)[:cap],
                        "score": 100,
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


def _ranked(materials: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """材料排序与去重：模块/报告真正文 > 选卡页正文 > 词面片段；同 path 只留最高位。

    合成窗口只看前几条：真正文必须先进窗口；同页的词面片段与选卡正文
    不得重复占位。
    """

    def key(material: Dict[str, Any]) -> tuple:
        source = str(material.get("source") or "")
        try:
            score = int(material.get("score") or 0)
        except (TypeError, ValueError):
            score = 0
        if source in {"module_doc", "report"}:
            return (0, 0)
        if source == "wiki_doc":
            return (1, -score)
        return (2, -score)

    seen_paths: set = set()
    out: List[Dict[str, Any]] = []
    for material in sorted(materials, key=key):
        path = str(material.get("path") or "")
        if path and path in seen_paths:
            continue
        if path:
            seen_paths.add(path)
        out.append(material)
    return out


def _relevant(material: Dict[str, Any]) -> bool:
    """材料相关性闸：得分制命中须过阈值；确定性来源（选卡正文/模块文档/报告/代码）直接算。"""
    from core.modules.agent.core.policy.conf import KNOWLEDGE_RELEVANCE_MIN_SCORE

    if str(material.get("source") or "") in {
        "wiki_doc",
        "module_doc",
        "report",
        "code",
    }:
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
