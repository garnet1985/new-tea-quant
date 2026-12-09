"""read_strategy_entity_report：按股票读本次回测实体事实（摘要）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from core.modules.agent_legacy.core.code.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.strategy import Strategy

_LAYERS = ("enum", "price", "portfolio")


def read_strategy_entity_report(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """读某策略某 version 下单只股票的机会/投资摘要。"""
    args = dict(arguments or {})
    optional = {"version_id", "layer"}
    if set(args) - ({"key", "stock_id"} | optional):
        return {
            "ok": False,
            "error": "只接受参数 key、stock_id，以及可选 version_id、layer",
        }
    stock_id = str(args.get("stock_id") or "").strip()
    if not stock_id:
        return {"ok": False, "error": "stock_id 不能为空"}
    layer_raw = str(args.get("layer") or "").strip()
    if layer_raw and layer_raw not in _LAYERS:
        return {"ok": False, "error": "layer 只能是 enum、price 或 portfolio"}

    parsed = parse_strategy_key({"key": args.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _rel = located
    if not folder.is_dir():
        return {"ok": False, "key": parsed, "error": f"策略不存在: {parsed}"}

    sim_root = folder / "results" / "simulations"
    version_id = str(args.get("version_id") or "").strip().lstrip("v")
    prefer_layer = layer_raw or "price"
    if not version_id:
        version_id = _latest_main_version(sim_root, prefer_layer)
        if not version_id:
            for layer in _LAYERS:
                version_id = _latest_main_version(sim_root, layer)
                if version_id:
                    break
    if not version_id or not _safe_version(version_id):
        return {
            "ok": False,
            "key": parsed,
            "stock_id": stock_id,
            "error": "没有可读的回测版本；请先跑机会盘点或价格回测",
        }

    version_dir = sim_root / version_id
    layers = (layer_raw,) if layer_raw else _LAYERS
    out: Dict[str, Any] = {
        "ok": True,
        "key": parsed,
        "stock_id": stock_id,
        "version_id": version_id,
        "layers": {},
        "note": (
            "只含本版本回测事实。解释时只用这些字段；"
            "若某层 missing=true 表示该层没有这只股票的产物。"
            "禁止据此荐股或外推未出现的数字。"
        ),
    }
    any_hit = False
    for layer in layers:
        step_dir = version_dir / layer
        if not step_dir.is_dir():
            out["layers"][layer] = {"missing": True, "reason": "该层目录不存在"}
            continue
        if layer == "enum":
            block = _enum_block(step_dir, stock_id)
        elif layer == "price":
            block = _price_block(step_dir, stock_id)
        else:
            block = _portfolio_block(version_dir, stock_id)
        out["layers"][layer] = block
        if not block.get("missing"):
            any_hit = True

    if not any_hit:
        out["ok"] = False
        out["error"] = (
            f"版本 {version_id} 各层均无股票 {stock_id} 的回测产物"
            "（可能未进样本、无机会，或代码/名称不匹配）"
        )
    return out


def _enum_block(step_dir: Path, stock_id: str) -> Dict[str, Any]:
    if not Strategy.enum_entity_has_data(step_dir, stock_id):
        return {"missing": True, "reason": "无机会盘点结果"}
    rows = Strategy.load_enum_entity_results(step_dir, stock_id)
    briefs = [_brief_enum(row) for row in rows[:12]]
    return {
        "missing": False,
        "opportunity_count": len(rows),
        "opportunities": briefs,
        "truncated": len(rows) > 12,
    }


def _price_block(step_dir: Path, stock_id: str) -> Dict[str, Any]:
    if not Strategy.price_entity_has_investments(step_dir, stock_id):
        return {"missing": True, "reason": "无价格回测投资记录"}
    investments = Strategy.load_price_investments(step_dir, stock_id)
    goals = Strategy.load_price_goals(step_dir, stock_id)
    briefs = [_brief_investment(row) for row in investments[:12]]
    return {
        "missing": False,
        "investment_count": len(investments),
        "investments": briefs,
        "goal_count": len(goals) if isinstance(goals, list) else 0,
        "truncated": len(investments) > 12,
    }


def _portfolio_block(version_dir: Path, stock_id: str) -> Dict[str, Any]:
    """资金层：从事件时间线里筛与该股相关的成交摘要。"""
    port_dir = version_dir / "portfolio"
    if not port_dir.is_dir():
        return {"missing": True, "reason": "无资金模拟目录"}
    try:
        timeline = Strategy.build_portfolio_event_timeline(version_dir)
    except Exception as exc:
        return {"missing": True, "reason": f"无法读资金事件: {exc}"}
    events = _timeline_events(timeline)
    matched = [e for e in events if _event_mentions_stock(e, stock_id)]
    if not matched:
        return {"missing": True, "reason": "资金事件中无该股票"}
    return {
        "missing": False,
        "event_count": len(matched),
        "events": matched[:16],
        "truncated": len(matched) > 16,
    }


def _timeline_events(timeline: Any) -> List[Dict[str, Any]]:
    if timeline is None:
        return []
    if isinstance(timeline, dict):
        raw = timeline.get("events") or timeline.get("marks") or timeline.get("trades")
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, dict)]
        return []
    for attr in ("events", "marks", "trades"):
        raw = getattr(timeline, attr, None)
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, dict)]
    if hasattr(timeline, "to_dict"):
        try:
            return _timeline_events(timeline.to_dict())
        except Exception:
            return []
    return []


def _event_mentions_stock(event: Dict[str, Any], stock_id: str) -> bool:
    sid = str(stock_id or "").strip()
    for key in ("stock_id", "entity_id", "code", "symbol", "id"):
        if str(event.get(key) or "").strip() == sid:
            return True
    stock = event.get("stock")
    if isinstance(stock, dict) and str(stock.get("id") or "").strip() == sid:
        return True
    text = json_safe_dump(event)
    return sid in text


def _brief_enum(row: Any) -> Dict[str, Any]:
    data = _as_dict(row)
    out: Dict[str, Any] = {}
    for key in (
        "trigger_date",
        "trigger_price",
        "side",
        "kind",
        "status",
        "note",
    ):
        val = data.get(key)
        if val not in (None, ""):
            out[key] = val
    stock = data.get("stock")
    if isinstance(stock, dict):
        name = str(stock.get("name") or stock.get("display_name") or "").strip()
        if name:
            out["stock_name"] = name
    return out or {"raw_keys": sorted(data.keys())[:8]}


def _brief_investment(row: Any) -> Dict[str, Any]:
    data = _as_dict(row)
    out: Dict[str, Any] = {}
    for key in ("trigger_date", "lifecycle", "status"):
        val = data.get(key)
        if val not in (None, ""):
            out[key] = val
    entry = data.get("entry") if isinstance(data.get("entry"), dict) else {}
    exit_info = data.get("exit_info") if isinstance(data.get("exit_info"), dict) else {}
    outcome = data.get("outcome") if isinstance(data.get("outcome"), dict) else {}
    holding = data.get("holding") if isinstance(data.get("holding"), dict) else {}
    if entry.get("date") or entry.get("entry_date"):
        out["entry_date"] = entry.get("date") or entry.get("entry_date")
    if entry.get("price") is not None:
        out["entry_price"] = _num(entry.get("price"))
    if exit_info.get("date") or exit_info.get("exit_date"):
        out["exit_date"] = exit_info.get("date") or exit_info.get("exit_date")
    if exit_info.get("price") is not None:
        out["exit_price"] = _num(exit_info.get("price"))
    for key in ("weighted_roi", "price_return", "roi"):
        if outcome.get(key) is not None:
            out[key] = _num(outcome.get(key))
            break
    if holding.get("holding_days") is not None:
        out["holding_days"] = holding.get("holding_days")
    elif holding.get("bars") is not None:
        out["holding_bars"] = holding.get("bars")
    return out


def _as_dict(row: Any) -> Dict[str, Any]:
    if isinstance(row, dict):
        return row
    if hasattr(row, "to_dict"):
        try:
            payload = row.to_dict()
            if isinstance(payload, dict):
                return payload
        except Exception:
            return {}
    return {}


def _num(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    return value


def json_safe_dump(value: Any) -> str:
    try:
        import json

        return json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(value)


def _latest_main_version(sim_root: Path, layer: str) -> str:
    best = 0
    if not sim_root.is_dir():
        return ""
    for child in sim_root.iterdir():
        if not child.name.isdigit():
            continue
        if (child / layer / "overall_report.json").is_file():
            best = max(best, int(child.name))
    return str(best) if best else ""


def _safe_version(version_id: str) -> bool:
    text = str(version_id or "").strip()
    if not text or "/" in text or "\\" in text or ".." in text:
        return False
    head, sep, tail = text.partition("-")
    if not head.isdigit():
        return False
    if not sep:
        return True
    for prefix in ("attr", "roll"):
        if tail.startswith(prefix):
            number = tail[len(prefix) :]
            return number.isdigit() and int(number) > 0
    return False
