"""荐股红线答复：委托 ``refuse_guide`` pattern（软拒三槽 / 硬拒）。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.executor.redline.refuse_guide import format_refuse_guide


def format_redline_reply(
    text: str,
    *,
    session_id: str,
    summaries_result: Dict[str, Any] | None = None,
) -> str:
    """按 refuse_guide 出答复；软拒后标记会话已引导并记下动机。"""
    return format_refuse_guide(
        text, session_id=session_id, summaries_result=summaries_result
    )


def format_strategy_summaries_reply(result: Dict[str, Any]) -> str:
    """仅拼策略摘要块（不含 soft/hard 链条；列表失败时的只读展示）。"""
    if not isinstance(result, dict) or not result.get("ok"):
        err = ""
        if isinstance(result, dict):
            err = str(result.get("error") or "").strip()
        detail = f"（{err}）" if err else ""
        return load_reply("redline_list_unavailable", variables={"detail": detail})
    rows = result.get("strategies") if isinstance(result.get("strategies"), list) else []
    if not rows:
        return load_reply("redline_empty")
    lines: List[str] = [load_reply("redline_head"), ""]
    lines.extend(_strategy_lines(rows))
    lines.extend(["", load_reply("redline_foot")])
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
