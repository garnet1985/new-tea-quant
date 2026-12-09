"""报告明细：实体榜 / 净值曲线摘要（present / 报告解读）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from core.modules.agent_legacy.core.code.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.agent_legacy.core.code.tools.strategy.entity_report import (
    _latest_main_version,
    _safe_version,
)
from core.modules.strategy import Strategy

_ENTITY_LAYERS = frozenset({"enum", "price"})
_SERIES_LAYERS = frozenset({"portfolio", "price"})


def list_strategy_entities(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """读某层 entity_list 前若干条（按指标排序），供报告解读点名。"""
    args = dict(arguments or {})
    extra = set(args) - {"key", "layer", "version_id", "limit", "sort_by"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    layer = str(args.get("layer") or "price").strip() or "price"
    if layer not in _ENTITY_LAYERS:
        return {"ok": False, "error": "layer 只能是 enum 或 price（资金层无 entity_list）"}
    limit = _clamp_int(args.get("limit"), default=12, lo=1, hi=40)
    sort_by = str(args.get("sort_by") or "avg_roi").strip() or "avg_roi"

    located = _locate(args)
    if isinstance(located, dict):
        return located
    key, folder, version_id = located
    step_dir = folder / "results" / "simulations" / version_id / layer
    if not step_dir.is_dir():
        return {
            "ok": False,
            "key": key,
            "layer": layer,
            "version_id": version_id,
            "error": "该层目录不存在；请先跑对应回测",
        }

    raw = Strategy.load_entity_list_ui(layer, step_dir)
    if not isinstance(raw, dict) or not raw:
        return {
            "ok": False,
            "key": key,
            "layer": layer,
            "version_id": version_id,
            "error": "没有 entity_list 产物",
        }

    rows: List[Dict[str, Any]] = []
    keep = (
        "stock_name",
        "win_rate",
        "avg_roi",
        "avg_duration_in_days",
        "expiration_ratio",
        "total_investments",
        "opportunities",
        "completion_rate",
        "avg_gap_days",
    )
    for eid, payload in raw.items():
        if not isinstance(payload, dict):
            continue
        row: Dict[str, Any] = {"entity_id": str(eid)}
        for k in keep:
            if k in payload:
                row[k] = payload.get(k)
        rows.append(row)

    def _sort_key(item: Dict[str, Any]) -> Tuple[float, str]:
        val = item.get(sort_by)
        try:
            num = float(val) if val is not None else float("-inf")
        except (TypeError, ValueError):
            num = float("-inf")
        return (num, str(item.get("entity_id") or ""))

    rows.sort(key=_sort_key, reverse=True)
    clipped = rows[:limit]
    return {
        "ok": True,
        "key": key,
        "layer": layer,
        "version_id": version_id,
        "sort_by": sort_by,
        "total_entities": len(rows),
        "entities": clipped,
        "note": (
            "只含本版本实体摘要榜。解释时只用这些字段；"
            "不要编造未出现的股票或数字；禁止据此荐股。"
        ),
    }


def read_sim_series(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """读资金净值或价格累计 ROI 曲线摘要（降采样）。"""
    args = dict(arguments or {})
    extra = set(args) - {
        "key",
        "layer",
        "metric",
        "version_id",
        "entity_id",
        "start_date",
        "end_date",
        "max_points",
    }
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    key = str(args.get("key") or "").strip()
    if not key:
        return {"ok": False, "error": "key 不能为空"}
    layer = str(args.get("layer") or "portfolio").strip() or "portfolio"
    if layer not in _SERIES_LAYERS:
        return {"ok": False, "error": "layer 只能是 portfolio 或 price"}
    metric = str(args.get("metric") or "").strip()
    if not metric:
        metric = "equity" if layer == "portfolio" else "cum_exit_roi"
    if layer == "portfolio" and metric != "equity":
        return {"ok": False, "error": "portfolio 仅支持 metric=equity"}
    if layer == "price" and metric != "cum_exit_roi":
        return {"ok": False, "error": "price 仅支持 metric=cum_exit_roi"}
    entity_id = str(args.get("entity_id") or "").strip()
    if layer == "price" and not entity_id:
        return {"ok": False, "error": "price 层须提供 entity_id"}

    max_points = _clamp_int(args.get("max_points"), default=40, lo=5, hi=120)
    version = str(args.get("version_id") or "").strip().lstrip("v") or "latest"
    item = {
        "strategy_key": key,
        "version": version,
        "layer": layer,
        "metric": metric,
        "entity_id": entity_id,
    }
    try:
        points, meta = Strategy.load_sim_series_points(
            item,
            start_date=str(args.get("start_date") or ""),
            end_date=str(args.get("end_date") or ""),
        )
    except Exception as exc:
        return {"ok": False, "key": key, "error": str(exc)}

    sampled = _downsample(points, max_points)
    values = [float(v) for _d, v in points]
    first = sampled[0] if sampled else None
    last = sampled[-1] if sampled else None
    return {
        "ok": True,
        "key": key,
        "layer": layer,
        "metric": metric,
        "entity_id": entity_id or None,
        "resolved_version": meta.get("resolved_version"),
        "point_count": len(points),
        "sample_count": len(sampled),
        "first": {"date": first[0], "value": round(float(first[1]), 6)} if first else None,
        "last": {"date": last[0], "value": round(float(last[1]), 6)} if last else None,
        "min_value": round(min(values), 6) if values else None,
        "max_value": round(max(values), 6) if values else None,
        "points": [
            {"date": d, "value": round(float(v), 6)} for d, v in sampled
        ],
        "note": (
            "曲线已降采样。只用返回的点解释走势；"
            "不要外推未覆盖区间；禁止据此荐股。"
        ),
    }


def _locate(args: Dict[str, Any]) -> tuple[str, Path, str] | Dict[str, Any]:
    parsed = parse_strategy_key({"key": args.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _rel = located
    if not folder.is_dir():
        return {"ok": False, "key": parsed, "error": f"策略不存在: {parsed}"}
    layer = str(args.get("layer") or "price").strip() or "price"
    version_id = str(args.get("version_id") or "").strip().lstrip("v")
    sim_root = folder / "results" / "simulations"
    if not version_id:
        version_id = _latest_main_version(sim_root, layer)
    if not version_id or not _safe_version(version_id):
        return {
            "ok": False,
            "key": parsed,
            "error": "没有可读的回测版本；请先跑对应层",
        }
    return parsed, folder, version_id


def _clamp_int(raw: Any, *, default: int, lo: int, hi: int) -> int:
    try:
        value = int(raw) if raw is not None else default
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, value))


def _downsample(
    points: List[Tuple[str, float]], max_points: int
) -> List[Tuple[str, float]]:
    if len(points) <= max_points:
        return list(points)
    if max_points <= 2:
        return [points[0], points[-1]]
    out: List[Tuple[str, float]] = [points[0]]
    inner = max_points - 2
    step = (len(points) - 1) / (inner + 1)
    for i in range(1, inner + 1):
        idx = int(round(i * step))
        idx = max(1, min(len(points) - 2, idx))
        out.append(points[idx])
    out.append(points[-1])
    # 去重保序
    seen = set()
    unique: List[Tuple[str, float]] = []
    for item in out:
        if item[0] in seen:
            continue
        seen.add(item[0])
        unique.append(item)
    return unique
