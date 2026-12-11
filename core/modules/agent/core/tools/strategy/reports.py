"""read_report：合并各 read_*_report（传参 kind）。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.tools.strategy import read_reports as rr
from core.modules.agent.core.tools.strategy import entity_report as er
from core.modules.agent.core.tools.strategy import report_detail_tools as detail
from core.modules.agent.core.tools.tag import read_reports as tag_rr

# kind → (module, attr) 运行时 getattr，便于测试 patch
_HANDLER_ATTRS: Dict[str, tuple[object, str]] = {
    "execution": (rr, "read_execution_report"),
    "attribution": (rr, "read_attribution_report"),
    "rolling": (rr, "read_rolling_report"),
    "scan": (rr, "read_scan_report"),
    "tag": (tag_rr, "read_tag_report"),
    "entity": (er, "read_strategy_entity_report"),
    "sim_series": (detail, "read_sim_series"),
}

REPORT_KINDS = frozenset(_HANDLER_ATTRS)

# 各 kind 允许透传的参数（除 kind 外）
_PASSTHROUGH: Dict[str, frozenset[str]] = {
    "execution": frozenset({"key", "layer", "layers", "version_id"}),
    "attribution": frozenset({"key", "layer", "group_id"}),
    "rolling": frozenset({"key"}),
    "scan": frozenset({"key", "date"}),
    "tag": frozenset({"key", "version_id"}),
    "entity": frozenset({"key", "stock_id", "layer", "version_id"}),
    "sim_series": frozenset(
        {
            "key",
            "layer",
            "metric",
            "version_id",
            "entity_id",
            "start_date",
            "end_date",
            "max_points",
        }
    ),
}


def read_report(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一读报告。``kind``: execution | attribution | rolling | scan | tag | entity | sim_series。"""
    args = dict(arguments or {})
    raw_kind = args.pop("kind", None)
    kind_key = str(raw_kind or "").strip().lower()
    if not kind_key:
        return {
            "ok": False,
            "error": (
                "缺少 kind。"
                f"可选: {', '.join(sorted(REPORT_KINDS))}"
            ),
        }
    if kind_key not in _HANDLER_ATTRS:
        return {
            "ok": False,
            "error": (
                f"未知 kind={kind_key!r}。"
                f"可选: {', '.join(sorted(REPORT_KINDS))}"
            ),
        }
    canonical = kind_key

    allowed = _PASSTHROUGH[canonical]
    extra = set(args) - allowed
    if extra:
        return {
            "ok": False,
            "error": f"kind={canonical} 不支持的参数: {', '.join(sorted(extra))}",
        }

    mod, attr = _HANDLER_ATTRS[canonical]
    out = getattr(mod, attr)(args)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("kind", canonical)
    return out
