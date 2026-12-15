"""Strategy how-to 短目录：固定清单 + LLM 选卡（失败时弱启发式兜底）。

与 nav 分流同构：有 provider → 模型只输出 doc_id；否则 / 失败 → 正则启发式。
正文加载后由 worker 注入，避免主模型自由 path 瞎读。
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HowToCard:
    doc_id: str
    title: str
    when: str
    # knowledge=ntq_knowledge wiki 相对 path；userspace 相对 path
    path: str
    root: str = "knowledge"  # knowledge | userspace
    inject: bool = False  # True = author 包固定注入


# 用法知识 SSOT 在 ntq_knowledge wiki（模块 docs 只留 USER_GUIDE 与开发规格）
HOWTO_CARDS: Tuple[HowToCard, ...] = (
    HowToCard(
        "hooks",
        "钩子与参数",
        "写 strategy.py：钩子签名 / ctx / records / Series",
        "wiki/strategy/strategy_hooks.md",
        inject=True,
    ),
    HowToCard(
        "indicators",
        "技术指标字段",
        "indicators 声明与 rsi14/ma20/alias",
        "wiki/strategy/strategy_hooks.md",
    ),
    HowToCard(
        "write",
        "编写策略步骤",
        "从模板新建与启用",
        "wiki/strategy/write_strategy.md",
    ),
    HowToCard(
        "settings",
        "settings 怎么用",
        "market_id / core / goal.ratio / 采样与写盘纪律",
        "wiki/strategy/config_strategy_settings.md",
        inject=True,
    ),
    HowToCard(
        "run",
        "跑回测",
        "start_strategy_job / ignore_cache / 分层 job",
        "wiki/strategy/run_backtest.md",
    ),
    HowToCard(
        "report",
        "读回测报告",
        "分层诊断与 0 机会",
        "wiki/strategy/read_backtest_report.md",
    ),
    HowToCard(
        "workbench",
        "策略工作台",
        "Web 制定策略界面",
        "wiki/strategy/strategy_workbench.md",
    ),
    HowToCard(
        "decision",
        "决策者模式",
        "人机回放选仓（非默认 sim）",
        "wiki/strategy/decision_maker.md",
    ),
    HowToCard(
        "sharpe",
        "夏普口径",
        "资金层夏普怎么算",
        "wiki/strategy/strategy_portfolio.md",
    ),
    HowToCard(
        "tpl_settings",
        "空模板 settings",
        "合法 settings 整树",
        "system/templates/strategies/empty_strategy/settings.py",
        root="userspace",
    ),
    HowToCard(
        "tpl_strategy",
        "空模板 strategy",
        "StrategyHooks 骨架",
        "system/templates/strategies/empty_strategy/strategy.py",
        root="userspace",
    ),
    HowToCard(
        "ex_settings",
        "可跑对照 settings",
        "ma_cross_5_20 对照",
        "strategies/ma_cross_5_20/settings.py",
        root="userspace",
    ),
)

_BY_ID = {c.doc_id: c for c in HOWTO_CARDS}
_VALID_IDS = frozenset(_BY_ID)

_HOOKS_RE = re.compile(
    r"len\s*\(\s*records\s*\)|has_opportunity|StrategyHooks|is_opportunity|"
    r"Records|Series|record_of_today|ctx\.settings|mean_of\s*\(\s*-",
    re.I,
)
_IND_RE = re.compile(
    r"indicator|rsi\d*|ma\d+|macd|alias|list_indicators|臆造",
    re.I,
)
_SETTINGS_RE = re.compile(
    r"simulation|meta\.key|is_enabled|data_key|min_required|"
    r"settings|goal\.|不存在或未启用|缺少|must be|必填",
    re.I,
)
_RUN_RE = re.compile(
    r"start_strategy_job|ignore_cache|job=|缓存|fingerprint|开跑",
    re.I,
)
_REPORT_RE = re.compile(
    r"机会为?\s*0|zero.?opp|read_report|夏普|回撤|报告",
    re.I,
)
_WRITE_RE = re.compile(r"create|模板|empty_strategy|新建", re.I)
_SHARPE_RE = re.compile(r"夏普|sharpe", re.I)
_DECISION_RE = re.compile(r"决策者|decision.?maker", re.I)


def catalog_index_text(*, exclude_ids: Optional[Sequence[str]] = None) -> str:
    skip = {str(x).strip() for x in (exclude_ids or []) if str(x).strip()}
    lines: List[str] = []
    for c in HOWTO_CARDS:
        mark = "（已读）" if c.doc_id in skip else ""
        lines.append(f"- {c.doc_id}: {c.when} → {c.path}{mark}")
    return "\n".join(lines)

def card_by_id(doc_id: str) -> Optional[HowToCard]:
    return _BY_ID.get(str(doc_id or "").strip())


def doc_read_key_for_card(card: HowToCard) -> str:
    if card.root == "knowledge":
        return f"read:knowledge:{card.path}"
    return f"read:userspace::{card.path}"


def load_card_body(card: HowToCard, *, max_chars: int = 8_000) -> str:
    """读卡片正文；knowledge 卡走 ntq_knowledge wiki，userspace 卡经 PathManager，失败则空。"""
    try:
        if card.root == "knowledge":
            from core.modules.ntq_knowledge import NtqKnowledge

            out = NtqKnowledge.read_page(card.path, max_chars=max_chars)
            if not out.get("ok"):
                return ""
            return str(out.get("content") or "").strip()
        from core.infra.project_context import PathManager

        path = Path(PathManager.get_userspace_dir()) / card.path
        text = path.read_text(encoding="utf-8").strip()
    except Exception:
        return ""
    if not text:
        return ""
    if len(text) > max_chars:
        text = text[:max_chars] + "\n…\n"
    return text


def _strong_howto_matches(hint: str) -> List[str]:
    """强关键字命中（有把握才跳过 LLM，避免官网空响多烧一轮）。"""
    raw = str(hint or "")
    ordered: List[str] = []
    if _SHARPE_RE.search(raw):
        ordered.append("sharpe")
    if _DECISION_RE.search(raw):
        ordered.append("decision")
    if _HOOKS_RE.search(raw):
        ordered.append("hooks")
    if _IND_RE.search(raw):
        ordered.append("indicators")
    if _SETTINGS_RE.search(raw):
        ordered.extend(["settings", "tpl_settings"])
    if _RUN_RE.search(raw):
        ordered.append("run")
    if _REPORT_RE.search(raw):
        ordered.append("report")
    if _WRITE_RE.search(raw):
        ordered.extend(["write", "tpl_strategy"])
    return ordered


def pick_howto_heuristic(
    hint: str,
    *,
    tried_ids: Optional[Sequence[str]] = None,
) -> str:
    """无模型时的弱兜底：错误关键字 → doc_id。"""
    skip = {str(x).strip() for x in (tried_ids or []) if str(x).strip()}
    ordered = _strong_howto_matches(hint)
    # 默认写盘失败：settings → hooks → template
    ordered.extend(
        ["settings", "hooks", "tpl_settings", "indicators", "run", "report", "ex_settings"]
    )

    for doc_id in ordered:
        if doc_id in _VALID_IDS and doc_id not in skip:
            return doc_id
    for c in HOWTO_CARDS:
        if c.doc_id not in skip:
            return c.doc_id
    return "hooks"


def pick_howto_doc(
    hint: str,
    *,
    tried_ids: Optional[Sequence[str]] = None,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> str:
    """强启发式优先；否则 LLM；再失败则完整启发式。

    官网空响应时跳过 LLM 直落启发式，少烧一轮分类猫粮。
    """
    tried = [str(x).strip() for x in (tried_ids or []) if str(x).strip()]
    skip = set(tried)
    for doc_id in _strong_howto_matches(hint):
        if doc_id in _VALID_IDS and doc_id not in skip:
            return doc_id
    pid = str(provider_id or "").strip()
    if pid:
        decided = _pick_howto_llm(
            hint,
            tried_ids=tried,
            provider_id=pid,
            billing=billing,
            session_id=session_id,
        )
        if decided and decided in _VALID_IDS:
            return decided
    return pick_howto_heuristic(hint, tried_ids=tried)


def _pick_howto_llm(
    hint: str,
    *,
    tried_ids: Sequence[str],
    provider_id: str,
    billing: Optional[Dict[str, Any]],
    session_id: str,
) -> Optional[str]:
    from core.modules.agent.contracts import AgentError
    from core.modules.agent.core.infra.llm.complete import (
        accumulate_billing,
        complete_result,
        note_ask,
    )
    from core.modules.agent.core.infra.llm.decision import json_object
    from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
    from core.modules.agent.core.infra.llm.turn_context import get_turn_id
    from core.modules.agent.core.policy.conf import (
        CLASSIFIER_MAX_TOKENS_LIGHT,
        CLASSIFIER_TEMPERATURE,
        PRODUCT_PROVIDER_ID,
    )

    try:
        extra = None
        if provider_id == PRODUCT_PROVIDER_ID:
            ntq: Dict[str, Any] = {"phase": "navigate", "intent": None}
            turn_id = ""
            if isinstance(billing, dict):
                turn_id = str(billing.get("turn_id") or "").strip()
            if not turn_id:
                turn_id = get_turn_id()
            if turn_id:
                ntq["turn_id"] = turn_id
            extra = {"ntq": ntq}

        index = catalog_index_text(exclude_ids=tried_ids)
        tried_s = "、".join(tried_ids) if tried_ids else "（无）"
        user_body = (
            f"失败/需求：\n{str(hint or '').strip() or '（未提供）'}\n\n"
            f"已读 id：{tried_s}\n\n短目录：\n{index}"
        )
        if session_id:
            user_body = f"{user_body}\n\n（session={session_id}）"

        messages = [
            {
                "role": "system",
                "content": load_prompt("intents/work/prompts/howto_pick.md").rstrip(),
            },
            {"role": "user", "content": user_body},
        ]
        result = complete_result(
            messages,
            provider_id=provider_id,
            max_tokens=CLASSIFIER_MAX_TOKENS_LIGHT,
            temperature=CLASSIFIER_TEMPERATURE,
            extra_body=extra,
        )
        accumulate_billing(
            billing, result.ntq if isinstance(result.ntq, dict) else None
        )
        note_ask(
            billing,
            phase="navigate",
            intent="howto_pick",
            messages=messages,
            reply=result.reply,
            usage=result.usage if isinstance(result.usage, dict) else None,
            ntq=result.ntq if isinstance(result.ntq, dict) else None,
            model=str(result.model or ""),
            provider_id=str(result.provider_id or provider_id or ""),
        )
        payload = json_object(result.reply)
        if not isinstance(payload, dict):
            try:
                payload = json.loads(str(result.reply or "").strip())
            except (TypeError, ValueError, json.JSONDecodeError):
                payload = None
        if not isinstance(payload, dict):
            return None
        doc_id = str(payload.get("doc_id") or "").strip().lower()
        return doc_id if doc_id in _VALID_IDS else None
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("howto pick failed: %s", exc)
    except Exception as exc:
        logger.warning("howto pick unexpected: %s", exc)
    return None


def resolve_and_load(
    hint: str,
    *,
    tried_ids: Optional[Sequence[str]] = None,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> Tuple[HowToCard, str]:
    """选卡并加载正文；正文空时仍返回 card。"""
    doc_id = pick_howto_doc(
        hint,
        tried_ids=tried_ids,
        provider_id=provider_id,
        billing=billing,
        session_id=session_id,
    )
    card = card_by_id(doc_id) or HOWTO_CARDS[0]
    body = load_card_body(card)
    return card, body


__all__ = [
    "HOWTO_CARDS",
    "HowToCard",
    "card_by_id",
    "catalog_index_text",
    "doc_read_key_for_card",
    "load_card_body",
    "pick_howto_doc",
    "pick_howto_heuristic",
    "resolve_and_load",
]
