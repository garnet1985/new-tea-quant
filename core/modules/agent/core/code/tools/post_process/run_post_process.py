"""内部助手：post_process_ops(resource=control, action=run)。用已有扫描结果显式试跑某 PostProcessor。"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

from core.modules.agent.core.code.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.post_process import PostProcess


def run_post_process(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """从策略扫描产物建 session，显式跑指定 post_processor（忽略 is_enabled）。"""
    args = dict(arguments or {})
    extra = set(args) - {"processor_key", "strategy_key", "date", "limit"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    processor_key = str(args.get("processor_key") or "").strip()
    if not processor_key:
        return {"ok": False, "error": "processor_key 不能为空"}
    parsed = parse_strategy_key(
        {"key": args.get("strategy_key")}, only={"key"}
    )
    if isinstance(parsed, dict):
        err = str(parsed.get("error") or "strategy_key 无效")
        return {"ok": False, "error": err.replace("key", "strategy_key")}
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _rel = located
    if not folder.is_dir():
        return {"ok": False, "error": f"策略不存在: {parsed}"}

    day = str(args.get("date") or "").strip()
    scan_root = folder / "results" / "scan"
    if not day:
        day = _latest_scan_date(scan_root)
    if not day.isdigit() or len(day) != 8:
        return {
            "ok": False,
            "error": "没有可读的扫描日；请先 start_strategy_job job=scan 或传入 date=YYYYMMDD",
        }
    opp_path = scan_root / day / "opportunities.csv"
    opportunities = _load_opportunities(opp_path, limit=_clamp(args.get("limit"), 80))
    goal = _goal_from_settings(folder / "settings.py")

    try:
        session = PostProcess.build_session_report(
            scan_date=day,
            strategy_name=parsed,
            opportunities=opportunities,
            goal=goal,
        )
        ok, err = PostProcess.validate_session(session)
        if not ok:
            return {"ok": False, "error": f"会话无效: {err}"}
        result = PostProcess.run_post_processor(processor_key, session)
    except Exception as exc:
        return {
            "ok": False,
            "processor_key": processor_key,
            "strategy_key": parsed,
            "date": day,
            "error": f"试跑失败: {exc}",
        }

    adapter_names = sorted(result.keys()) if isinstance(result, dict) else []
    return {
        "ok": True,
        "processor_key": processor_key,
        "strategy_key": parsed,
        "date": day,
        "opportunity_count": len(opportunities),
        "adapters_ran": adapter_names,
        "note": (
            "这是显式试跑（忽略方案 is_enabled）。"
            "不要把 adapter 输出当成投资建议；扫描后自动跑仍看总开关与方案启用。"
        ),
    }


def _latest_scan_date(root: Path) -> str:
    if not root.is_dir():
        return ""
    days = [
        path.name
        for path in root.iterdir()
        if path.is_dir()
        and path.name.isdigit()
        and len(path.name) == 8
        and (path / "scan_summary.json").is_file()
    ]
    return max(days) if days else ""


def _load_opportunities(path: Path, *, limit: int) -> List[Any]:
    if not path.is_file():
        return []
    out: List[Any] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for index, row in enumerate(csv.DictReader(handle)):
                stock = _json_cell(row.get("stock"))
                stock_id = str(row.get("stock_id") or stock.get("id") or "").strip()
                if not stock_id:
                    continue
                price_raw = row.get("trigger_price") or 0
                try:
                    price = float(price_raw)
                except (TypeError, ValueError):
                    price = 0.0
                item = SimpleNamespace(
                    stock_id=stock_id,
                    stock_name=str(
                        row.get("stock_name") or stock.get("name") or ""
                    ).strip(),
                    trigger_date=str(row.get("trigger_date") or "").strip(),
                    trigger_price=price,
                )
                out.append(
                    PostProcess.opportunity_from_scan_item(
                        item, strategy_name="", index=index
                    )
                )
                if len(out) >= limit:
                    break
    except OSError:
        return []
    return out


def _json_cell(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    text = str(value or "").strip()
    if not text.startswith("{"):
        return {}
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _goal_from_settings(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    # 轻量：不 exec；有 goal 块则交给 goal_summary；否则空
    if "goal" not in text:
        return {}
    try:
        # 复用 Facade：从已加载策略 settings 更稳，但避免再跑发现；空 goal 也可建 session
        return PostProcess.goal_summary_from_settings({})
    except Exception:
        return {}


def _clamp(raw: Any, default: int) -> int:
    try:
        value = int(raw) if raw is not None else default
    except (TypeError, ValueError):
        return default
    return max(1, min(200, value))
