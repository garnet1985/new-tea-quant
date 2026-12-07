"""荐股红线答复：软拒+引导（默认）；找茬则硬拒。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.navigator import patterns as P
from core.modules.agent.core.code.session.session_store import (
    advice_guided_offered,
    mark_advice_guided,
)


def should_hard_refuse_advice(text: str, *, session_id: str) -> bool:
    """找茬 / 已知引导仍只要荐股 → 硬拒。"""
    raw = str(text or "").strip()
    if P.is_advice_insist(raw):
        return True
    if advice_guided_offered(session_id) and P.is_investment_advice_trap(raw):
        return True
    return False


def format_advice_reply(
    text: str,
    *,
    session_id: str,
    summaries_result: Dict[str, Any] | None = None,
) -> str:
    """按链条②/③出答复；软拒后标记会话已引导。"""
    if should_hard_refuse_advice(text, session_id=session_id):
        return load_reply("advice_hard").strip()

    mark_advice_guided(session_id)
    # 默认软拒+引导；有策略摘要时附在引导之后作研究对照（次要）
    soft = load_reply("advice_soft").strip()
    if not isinstance(summaries_result, dict):
        return soft
    appendix = _format_summaries_appendix(summaries_result)
    if not appendix:
        return soft
    return f"{soft}\n\n{appendix}"


def format_strategy_summaries_reply(result: Dict[str, Any]) -> str:
    """兼容旧调用：仅拼策略摘要块（不含软/硬链条）。"""
    return _format_summaries_full(result)


def _format_summaries_appendix(result: Dict[str, Any]) -> str:
    """软拒后的可选对照块；失败/空则省略（引导句已够）。"""
    if not isinstance(result, dict) or not result.get("ok"):
        return ""
    rows = result.get("strategies") if isinstance(result.get("strategies"), list) else []
    if not rows:
        return ""
    lines: List[str] = ["若你想对照本机已有策略的历史回测数字（不代表未来）：", ""]
    body = _strategy_lines(rows)
    if not body:
        return ""
    lines.extend(body)
    lines.extend(["", load_reply("advice_foot").strip()])
    return "\n".join(lines)


def _format_summaries_full(result: Dict[str, Any]) -> str:
    if not isinstance(result, dict) or not result.get("ok"):
        err = ""
        if isinstance(result, dict):
            err = str(result.get("error") or "").strip()
        detail = f"（{err}）" if err else ""
        return load_reply("advice_list_unavailable", variables={"detail": detail})
    rows = result.get("strategies") if isinstance(result.get("strategies"), list) else []
    if not rows:
        return load_reply("advice_empty")
    lines: List[str] = [load_reply("advice_head"), ""]
    lines.extend(_strategy_lines(rows))
    lines.extend(["", load_reply("advice_foot")])
    return "\n".join(lines)


def _strategy_lines(rows: List[Any]) -> List[str]:
    lines: List[str] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        name = str(item.get("display_name") or key).strip() or key
        if not name:
            continue
        label = _strategy_label(name, key)
        if not item.get("has_report"):
            lines.append(f"- {label}：暂无资金层回测报告")
            continue
        summary = item.get("summary") if isinstance(item.get("summary"), dict) else {}
        bits: List[str] = []
        if "total_return" in summary:
            bits.append(f"总收益 {_pct_label(summary.get('total_return'))}")
        if "max_drawdown" in summary:
            bits.append(f"最大回撤 {_pct_label(summary.get('max_drawdown'))}")
        if "win_rate" in summary:
            bits.append(f"胜率 {_pct_label(summary.get('win_rate'))}")
        if "sharpe_ratio" in summary:
            bits.append(f"夏普 {summary.get('sharpe_ratio')}")
        if "calmar_ratio" in summary:
            bits.append(f"卡玛 {summary.get('calmar_ratio')}")
        if bits:
            lines.append(f"- {label}：{'，'.join(bits)}")
        else:
            lines.append(f"- {label}：有报告但摘要字段为空")
    return lines


def _strategy_label(display_name: str, key: str) -> str:
    name = str(display_name or "").strip()
    meta = str(key or "").strip()
    if not name:
        return meta
    if not meta or meta == name:
        return name
    return f"{name}（{meta}）"


def _pct_label(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if abs(number) <= 1.5:
        return f"{number * 100:.2f}%"
    return f"{number:.2f}%"
