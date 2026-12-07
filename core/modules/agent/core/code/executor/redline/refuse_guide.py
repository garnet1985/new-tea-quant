"""reply pattern ``refuse_guide``：``[refuse] → [guide] → [disclaimer?]``。

动作是 ``redline``。槽位按动机桶 A/B/E 填引导；F → 不组装，走硬拒。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.agent.core.code.executor.redline.motives import (
    MOTIVE_A,
    MOTIVE_B,
    MOTIVE_E,
    MOTIVE_F,
    detect_redline_motive,
    is_redline_insist,
)
from core.modules.agent.core.code.executor.shared.prompt_loader import load_reply
from core.modules.agent.core.code.nav import patterns as P
from core.modules.agent.core.code.memory.dialogue_memory import patch_dialogue_memory
from core.modules.agent.core.code.memory.session_store import (
    redline_guided_offered,
    mark_redline_guided,
)

PATTERN_NAME = "refuse_guide"

_GUIDE_KEYS = {
    MOTIVE_A: "redline_guide_A",
    MOTIVE_B: "redline_guide_B",
    MOTIVE_E: "redline_guide_E",
}


def should_hard_refuse(text: str, *, session_id: str) -> bool:
    raw = str(text or "").strip()
    if detect_redline_motive(raw) == MOTIVE_F or is_redline_insist(raw):
        return True
    if redline_guided_offered(session_id) and P.is_investment_advice_trap(raw):
        return True
    return False


def format_refuse_guide(
    text: str,
    *,
    session_id: str,
    summaries_result: Optional[Dict[str, Any]] = None,
) -> str:
    """硬拒短句；否则三槽软拒并写入对话态 motive / pattern。"""
    if should_hard_refuse(text, session_id=session_id):
        return load_reply("redline_hard").strip()

    motive = detect_redline_motive(text)
    if motive == MOTIVE_F:
        return load_reply("redline_hard").strip()

    mark_redline_guided(session_id)
    patch_dialogue_memory(
        session_id,
        last_motive=motive,
        last_pattern=PATTERN_NAME,
    )

    refuse = load_reply("redline_refuse").strip()
    guide_key = _GUIDE_KEYS.get(motive, _GUIDE_KEYS[MOTIVE_A])
    guide = load_reply(guide_key).strip()
    parts: List[str] = [refuse, guide]

    appendix = _disclaimer_appendix(summaries_result)
    if appendix:
        parts.append(appendix)
    return "\n\n".join(parts)


def _disclaimer_appendix(result: Optional[Dict[str, Any]]) -> str:
    """可选第三槽：本机策略历史对照（次要，不能替代引导）。"""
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
    lines.extend(["", load_reply("redline_foot").strip()])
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


__all__ = [
    "PATTERN_NAME",
    "format_refuse_guide",
    "should_hard_refuse",
]
