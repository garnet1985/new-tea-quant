"""search/reply — 用 short 材料拼可读答复（模板，不强制 LLM）。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, List, Mapping

from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.intents.search.lang_pref import (
    filter_hits_for_lang,
    resolve_reply_lang,
)


class SearchReplyChain(ChainStep):
    id: ClassVar[str] = "search/reply"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        path = list(ctx.short.get("path") or []) + ["reply"]
        draft = str(ctx.extras.get("search_draft") or "").strip()
        if not draft:
            draft = _compose_reply(ctx.short, user_text=str(ctx.user_text or ""))

        return StepResult(
            status="done",
            output=draft,
            summary="search/reply",
            short_patch={"intent": "search", "status": "done", "path": path},
        )


def _compose_reply(short: Dict[str, Any], *, user_text: str = "") -> str:
    local = list(short.get("local_hits") or [])
    web = list(short.get("web_hits") or [])
    brief = str(short.get("web_brief") or "").strip()
    lang = resolve_reply_lang(user_text=user_text)
    web = filter_hits_for_lang(web, lang=lang, limit=5)
    chunks: List[str] = []

    if local:
        chunks.append("本机查到的相关信息：")
        for hit in local[:5]:
            line = _format_hit(hit)
            if line:
                chunks.append(f"- {line}")

    if brief:
        # 远端已总结：简报为主，链接只作可选出处（且已滤异语）
        chunks.append(brief)
        cites = [_format_cite(h) for h in web[:3] if isinstance(h, dict)]
        cites = [c for c in cites if c]
        if cites:
            chunks.append("")
            chunks.append("参考来源：")
            for c in cites:
                chunks.append(f"- {c}")
    elif web:
        if any(h.get("source") == "spot_quote" for h in web):
            chunks.append("报价结果：")
        else:
            chunks.append("外网检索结果：")
        for hit in web[:5]:
            line = _format_hit(hit)
            if line:
                chunks.append(f"- {line}")

    if chunks:
        return "\n".join(chunks)

    if short.get("local_enough"):
        return "已在本机查过，但没有可核对的摘要条目。"
    if "web_search" in (short.get("path") or []):
        return "已走外网检索，但没有可用摘要。您可以换个说法再问一次。"
    return "暂未找到可核对的答案。您可以换个说法，或说明是本机资料还是外网新闻。"


def _format_cite(hit: Dict[str, Any]) -> str:
    title = str(hit.get("title") or "").strip()
    url = str(hit.get("url") or "").strip()
    if title and url:
        return f"[{title}]({url})"
    return title or url


def _format_hit(hit: Dict[str, Any]) -> str:
    if not isinstance(hit, dict):
        return str(hit)
    source = str(hit.get("source") or "")
    if source == "spot_quote":
        res = hit.get("result") or {}
        if isinstance(res, dict):
            symbol = res.get("symbol") or res.get("code") or res.get("name") or ""
            price = res.get("price") or res.get("last") or res.get("close")
            return f"{symbol} 现价 {price}".strip()
        return str(res)
    if source == "web":
        title = hit.get("title") or ""
        snippet = hit.get("snippet") or ""
        url = hit.get("url") or ""
        if title and url:
            bit = f"[{title}]({url})"
            if snippet:
                bit = f"{bit} — {snippet}"
            return bit
        bit = f"{title} — {snippet}".strip(" —")
        if url:
            bit = f"{bit} {url}".strip() if bit else str(url)
        return bit
    if source in {"wiki", "index"}:
        path = hit.get("path") or hit.get("title") or ""
        text = (hit.get("text") or "").replace("\n", " ")[:160]
        return f"{path}: {text}".strip(": ")
    if "item" in hit:
        item = hit["item"]
        if isinstance(item, dict):
            name = item.get("name") or item.get("key") or item.get("id") or item
            return f"{source}: {name}"
        return f"{source}: {item}"
    text = hit.get("text")
    return str(text) if text else ""
