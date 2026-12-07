"""回复收尾服务：多问拼段、免责与 [下一步] 归一；单段可先走 present 模版。

dispatch 只负责按队列跑执行器；最终给用户看的文字由本服务收口。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.code.reply.present import (
    resolve_present_scenario,
    run_present,
)

PRODUCT_DISCLAIMER = "新茶提供的仅仅是参考建议，无法为您的结果负责哦。"
_NEXT_ITEM_RE = re.compile(r"^(?:[-•*]|\d+[.)、])\s*(.+)$")


def present_outcome(
    user_text: str,
    outcome: Any,
    *,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> str:
    """单段结论：命中 scenario 则套模版，否则透传。"""
    if isinstance(outcome, str):
        conclusion = outcome.strip()
        tools_seen: Sequence[Any] = ()
    else:
        conclusion = str(outcome.get("reply") or "").strip()
        raw_tools = outcome.get("tools_seen")
        tools_seen = raw_tools if isinstance(raw_tools, list) else ()
    if not conclusion:
        return ""
    scenario = resolve_present_scenario(user_text, tools_seen)
    return run_present(
        conclusion=conclusion,
        scenario=scenario,
        provider_id=provider_id,
        billing=billing,
    )


def merge_queue_replies(parts: Sequence[Tuple[str, str]]) -> str:
    """多问按计划顺序合并：正文依次排，免责与 [下一步] 只留文末一次（下一步最多 2 条）。"""
    cleaned = [
        (str(h or "").strip(), str(r or "").strip())
        for h, r in parts
        if str(r or "").strip()
    ]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        return cleaned[0][1]

    bodies: List[str] = []
    collected_next: List[str] = []
    last_next: List[str] = []
    any_disc = False
    for heading, raw in cleaned:
        body, nexts, had_disc = peel_reply_tail(raw)
        any_disc = any_disc or had_disc
        if not body:
            continue
        if heading:
            bodies.append(f"## {heading}\n{body}")
        else:
            bodies.append(body)
        if nexts:
            collected_next.extend(nexts)
            last_next = nexts

    out = "\n\n".join(bodies).strip()
    if any_disc:
        out = f"{out}\n\n{PRODUCT_DISCLAIMER}".strip()
    chosen = dedupe_next(last_next or collected_next, limit=2)
    if chosen:
        out = f"{out}\n\n[下一步]\n" + "\n".join(f"- {item}" for item in chosen)
    return out.strip()


def peel_reply_tail(text: str) -> Tuple[str, List[str], bool]:
    """去掉文末免责与 [下一步]，返回 (正文, 下一步条目, 是否曾有免责)。"""
    raw = str(text or "").strip()
    if not raw:
        return "", [], False
    had_disc = PRODUCT_DISCLAIMER in raw
    body = raw.replace(PRODUCT_DISCLAIMER, "\n")
    nexts: List[str] = []
    marker = "[下一步]"
    if marker in body:
        head, _, rest = body.partition(marker)
        body = head
        for line in rest.splitlines():
            line = line.strip()
            if not line:
                continue
            match = _NEXT_ITEM_RE.match(line)
            if match:
                item = match.group(1).strip()
                if item:
                    nexts.append(item)
            elif not line.startswith("[") and len(nexts) < 4:
                nexts.append(line)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return body, nexts, had_disc


def dedupe_next(items: Sequence[str], *, limit: int) -> List[str]:
    out: List[str] = []
    seen: set[str] = set()
    for raw in items:
        item = str(raw or "").strip()
        if not item:
            continue
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= limit:
            break
    return out
