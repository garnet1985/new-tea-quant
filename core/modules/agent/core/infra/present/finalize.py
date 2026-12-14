"""回复收尾服务：多问拼段、免责与 [下一步] 归一；单段可先走 present 模版。

整轮由 ``pipeline.RunLoop`` / ``infra.loop`` 跑完后，最终给用户看的文字由本服务收口。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.infra.present.present import (
    resolve_present_scenario,
    run_present,
)

PRODUCT_DISCLAIMER = "新茶提供的仅仅是参考建议，无法为您的结果负责哦。"
_NEXT_ITEM_RE = re.compile(r"^(?:[-•*]|\d+[.)、])\s*(.+)$")
# 气泡内免责仅限回测 / 扫描结果（present scenario 或 read_report 的这些 kind）
_REPORT_KINDS = frozenset(
    {
        "scan",
        "execution",
        "attribution",
        "sim_series",
        "entity",
    }
)
_SOFT_DISC_RE = re.compile(
    r"(?:\n+\s*)?以上仅为研究思路[\s\S]*?新茶不对结果负责[。.]?\s*$"
)


def scenario_wants_disclaimer(
    scenario: Optional[str],
    tools_seen: Sequence[Any] = (),
) -> bool:
    """回测 / 扫描结果才带气泡免责。"""
    key = str(scenario or "").strip()
    if key.startswith("backtest_"):
        return True
    for row in tools_seen or ():
        if not isinstance(row, dict):
            continue
        if not row.get("ok"):
            continue
        if str(row.get("tool") or "").strip() != "read_report":
            continue
        if str(row.get("kind") or "").strip() in _REPORT_KINDS:
            return True
    return False


def strip_product_disclaimer(text: str) -> str:
    raw = str(text or "").strip()
    if not raw:
        return ""
    if PRODUCT_DISCLAIMER in raw:
        raw = raw.replace(PRODUCT_DISCLAIMER, "\n")
    raw = _SOFT_DISC_RE.sub("", raw)
    return re.sub(r"\n{3,}", "\n\n", raw).strip()


def ensure_product_disclaimer(text: str) -> str:
    raw = strip_product_disclaimer(text)
    if not raw:
        return ""
    return f"{raw}\n\n{PRODUCT_DISCLAIMER}".strip()


_STALL_REPLY_MARKERS = (
    "反复空转",
    "已先停住以免空耗",
    "连续多次只读文件",
    "连续多次调用了",
)


def _is_stall_conclusion(text: str) -> bool:
    body = str(text or "")
    return any(mark in body for mark in _STALL_REPLY_MARKERS)


def present_outcome(
    user_text: str,
    outcome: Any,
    *,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> str:
    """单段结论：命中 scenario 则套模版；仅回测/扫描结果保留免责。"""
    if isinstance(outcome, str):
        conclusion = outcome.strip()
        tools_seen: Sequence[Any] = ()
    else:
        conclusion = str(outcome.get("reply") or "").strip()
        raw_tools = outcome.get("tools_seen")
        tools_seen = raw_tools if isinstance(raw_tools, list) else ()
    if not conclusion:
        return ""
    # 空转停住原文勿套回测模版（否则会编成「报告未完成」假卡片再烧猫粮）
    if _is_stall_conclusion(conclusion):
        return strip_product_disclaimer(conclusion)
    from core.modules.agent.core.infra.present.fill_cards import fill_display_card

    filled = fill_display_card(tools_seen)
    if filled:
        card, card_kind = filled
        if card_kind in {
            "scan",
            "enum",
            "price",
            "portfolio",
            "strategy",
            "execution",
            "attribution",
            "rolling",
            "slice",
        }:
            return ensure_product_disclaimer(card)
        return strip_product_disclaimer(card)
    scenario = resolve_present_scenario(user_text, tools_seen)
    rendered = run_present(
        conclusion=conclusion,
        scenario=scenario,
        provider_id=provider_id,
        billing=billing,
    )
    if scenario_wants_disclaimer(scenario, tools_seen):
        return ensure_product_disclaimer(rendered)
    return strip_product_disclaimer(rendered)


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
