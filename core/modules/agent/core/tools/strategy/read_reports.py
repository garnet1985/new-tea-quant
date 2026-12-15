"""读进度、执行报告、归因报告和扫描摘要。只返回摘要，不回整份 JSON。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from core.modules.agent.core.infra.present.present import template_tool_note
from core.modules.agent.core.infra.present.present_metrics import metrics_prompt_blurb
from core.modules.agent.core.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.agent.core.tools.task_record import task_file
from core.modules.strategy import Strategy

_LAYER_LABEL = {"enum": "机会盘点", "price": "价格", "portfolio": "资金"}
_LAYERS = frozenset(_LAYER_LABEL)

# 执行报告摘要字段（SSOT；present highlight ⊆ 这些键）
ENUM_SUMMARY_FIELDS = (
    "total_opportunities",
    "total_stocks",
    "trigger_stocks",
    "trigger_ratio",
    "avg_per_stock",
    "completed_ratio",
    "unfinished_count",
    "mean_gap",
    "mean_duration",
    "dispersion_conclusion",
    "limit_up_buy_ratio",
    "limit_down_sell_ratio",
)
PRICE_SUMMARY_FIELDS = (
    "win_rate",
    "avg_roi",
    "annual_return",
    "annual_return_in_trading_days",
    "avg_duration_in_days",
    "avg_duration_in_trading_days",
    "total_investments",
    "total_win_investments",
    "total_loss_investments",
    "total_completed_investments",
    "completion_rate",
    "total_profit",
    "avg_profit_per_investment",
    "stocks_have_opportunities",
    "roi_p10",
    "roi_p25",
    "roi_p50",
    "roi_p75",
    "roi_p90",
    "roi_iqr",
    "roi_conclusion",
    "skipped_buy_at_limit_up",
    "skipped_sell_at_limit_down",
    "skipped_stock_status",
)
PORTFOLIO_SUMMARY_FIELDS = (
    "initial_capital",
    "final_total_equity",
    "total_return",
    "total_trades",
    "win_rate",
    "calmar_ratio",
    "sharpe_ratio",
    "sortino_ratio",
    "max_drawdown",
    "max_drawdown_duration_days",
    "average_open_positions",
    "capital_utilization_ratio_pct",
    "top5_profit_concentration_pct",
    "skipped_sell_below_min_lot",
)
SCAN_SUMMARY_FIELDS = (
    "date",
    "total_opportunities",
    "universe",
    "hit_stocks",
    "at_limit_up_count",
)
ATTRIBUTION_SUMMARY_FIELDS = (
    "headline",
    "sensitivity_rank",
    "sections",
    "scope_note",
    "analysis_mode",
)

def _layer_presentation_note(layer: str) -> str:
    scenario = {
        "price": "backtest_price",
        "enum": "backtest_enum",
        "portfolio": "backtest_portfolio",
    }.get(layer, "")
    if not scenario:
        return ""
    extra = metrics_prompt_blurb(scenario)
    if layer == "price":
        extra = f"{extra} 用户没要求时不要主动做止盈止损对照。".strip()
    return template_tool_note(scenario, extra=extra)


def read_progress(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """读一次后台任务的进度。未完成时不要据此编写结果数字。"""
    if set(arguments) != {"task_id"}:
        return {"ok": False, "error": "只接受参数 task_id"}
    task_id = str(arguments.get("task_id") or "").strip()
    path = task_file(task_id)
    if not path.is_file():
        return {"ok": False, "error": f"找不到任务: {task_id}"}
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "error": f"任务记录无法读取: {task_id}"}
    key = str(record.get("key") or "").strip()
    kind = str(record.get("kind") or "").strip()
    if kind == "scan":
        return _scan_progress(key, task_id)
    if kind == "tag":
        from core.modules.agent.core.tools.tag.read_reports import tag_progress

        return tag_progress(key, task_id)
    doc = Strategy.get_pipeline_progress(key, task_id, apply_stale=True)
    if not doc:
        return {"ok": False, "key": key, "task_id": task_id, "error": "进度不存在"}
    status = str(doc.get("status") or "").strip()
    step = doc.get("step") if isinstance(doc.get("step"), dict) else {}
    out: Dict[str, Any] = {
        "ok": True,
        "key": key,
        "task_id": task_id,
        "kind": record.get("kind"),
        "status": status,
        "progress": doc.get("progress"),
        "step": str(step.get("description") or step.get("name") or ""),
    }
    if doc.get("error"):
        out["error"] = str(doc.get("error"))
    if status == "completed" and isinstance(doc.get("result"), dict):
        out["result"] = doc.get("result")
    if status not in {"completed", "failed", "cancelled"}:
        out["note"] = "尚未结束。不要编写结果数字"
    return out


def _scan_progress(key: str, task_id: str) -> Dict[str, Any]:
    doc = Strategy.get_scan_progress(key, task_id)
    if not doc:
        return {"ok": False, "key": key, "task_id": task_id, "error": "进度不存在"}
    status = str(doc.get("status") or "").strip()
    out: Dict[str, Any] = {
        "ok": True,
        "key": key,
        "task_id": task_id,
        "kind": "scan",
        "status": status,
        "progress": doc.get("progress"),
    }
    if doc.get("reason"):
        out["error"] = str(doc.get("reason"))
    report = doc.get("report") if isinstance(doc.get("report"), dict) else {}
    if status == "completed" and report:
        summary = (
            report.get("summary") if isinstance(report.get("summary"), dict) else {}
        )
        out["result"] = {
            "date": str(report.get("date") or ""),
            "total_opportunities": report.get("total_opportunities"),
            "universe": report.get("total_stocks"),
            "hit_stocks": summary.get("total_stocks"),
            "at_limit_up_count": summary.get("at_limit_up_count"),
        }
        out["note"] = "扫描已结束。接着读 read_scan_report，不要编造股票"
    elif status not in {"completed", "failed", "cancelled"}:
        out["note"] = "尚未结束。不要编写机会名单"
    return out


def read_scan_report(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """读一次扫描摘要和前几条机会。不回整份名单。"""
    parsed = _locate_key(arguments, optional={"date"})
    if isinstance(parsed, dict) and parsed.get("ok") is False:
        return parsed
    key, folder = parsed
    day = str(arguments.get("date") or "").strip()
    root = folder / "results" / "scan"
    if not day:
        day = _latest_scan_date(root)
    if not day.isdigit() or len(day) != 8:
        return {"ok": False, "key": key, "error": "没有可读的扫描报告"}
    summary_path = root / day / "scan_summary.json"
    if not _inside(folder, summary_path) or not summary_path.is_file():
        return {
            "ok": False,
            "key": key,
            "error": f"扫描报告不存在: strategies/{key}/results/scan/{day}",
        }
    payload = _read_json(summary_path)
    if payload is None:
        return {"ok": False, "key": key, "error": "扫描报告无法解析"}
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    rows = _scan_rows(root / day / "opportunities.csv")
    meta = _strategy_meta(folder)
    return {
        "ok": True,
        "key": key,
        "display_name": meta.get("display_name") or key,
        "date": day,
        "total_opportunities": payload.get("total_opportunities"),
        "universe": payload.get("total_stocks"),
        "hit_stocks": summary.get("total_stocks"),
        "at_limit_up_count": summary.get("at_limit_up_count"),
        "opportunities": rows,
        "path": f"strategies/{key}/results/scan/{day}",
        "note": (
            "只列出前几条机会。没有出现的股票不要补充。"
            f" {template_tool_note('backtest_scan', extra=metrics_prompt_blurb('backtest_scan'))}"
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


def _scan_rows(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    import csv

    out: List[Dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                stock = _json_cell(row.get("stock"))
                out.append(
                    {
                        "stock_id": str(row.get("stock_id") or stock.get("id") or ""),
                        "stock_name": str(
                            row.get("stock_name") or stock.get("name") or ""
                        ),
                        "trigger_date": str(row.get("trigger_date") or ""),
                        "trigger_price": row.get("trigger_price") or "",
                    }
                )
                if len(out) >= 8:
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


def list_strategy_summaries(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """列出本机策略及最新一层执行报告摘要（默认资金层）。供客观陈述回测事实，不作投资建议。"""
    if not isinstance(arguments, dict) or not set(arguments) <= {"layer"}:
        return {"ok": False, "error": "只接受可选参数 layer"}
    layer = str(arguments.get("layer") or "portfolio").strip() or "portfolio"
    if layer not in _LAYERS:
        return {"ok": False, "error": "layer 只能是 enum、price 或 portfolio"}
    try:
        from core.modules.strategy import Strategy

        infos = Strategy.list_strategy_infos()
    except Exception as exc:
        return {"ok": False, "error": f"无法列出策略：{exc}"}

    strategies: List[Dict[str, Any]] = []
    for info in infos:
        if not isinstance(info, dict):
            continue
        meta_key = str(info.get("key") or "").strip()
        path_id = str(info.get("unique_relative_path") or "").strip()
        # 对外只用 meta.key；路径 id 仅用于定位目录，不写入摘要。
        lookup = path_id or meta_key
        if not lookup:
            continue
        public_key = meta_key or Path(lookup).name
        if not public_key:
            continue
        located = strategy_folder(lookup)
        if isinstance(located, dict):
            continue
        folder, _relative = located
        if not folder.is_dir():
            continue
        entry: Dict[str, Any] = {
            "key": public_key,
            "display_name": str(info.get("display_name") or public_key),
            "enabled": bool(info.get("is_enabled")),
            "has_report": False,
        }
        sim_root = folder / "results" / "simulations"
        version_id = _latest_main_version(sim_root, layer)
        if version_id and _safe_version(version_id):
            report_path = sim_root / version_id / layer / "overall_report.json"
            if _inside(folder, report_path) and report_path.is_file():
                payload = _read_json(report_path)
                summary = (
                    payload.get("summary")
                    if isinstance(payload, dict) and isinstance(payload.get("summary"), dict)
                    else {}
                )
                period = (
                    payload.get("backtest_period")
                    if isinstance(payload, dict)
                    and isinstance(payload.get("backtest_period"), dict)
                    else {}
                )
                entry.update(
                    {
                        "has_report": True,
                        "layer": layer,
                        "version_id": version_id,
                        "period": {
                            "start_date": period.get("start_date") or "",
                            "end_date": period.get("end_date") or "",
                        },
                        "summary": _pick(summary, _fields_for(layer)),
                    }
                )
        strategies.append(entry)
        if len(strategies) >= 24:
            break

    return {
        "ok": True,
        "layer": layer,
        "count": len(strategies),
        "strategies": strategies,
        "note": (
            "这些是本机历史回测摘要，只供研究陈述；"
            "不要据此给出投资建议或「会赚钱」的推荐。"
        ),
    }


def read_execution_report(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """读枚举、价格或资金层的 overall_report 摘要。

    - 单层：传 ``layer``
    - 多层一次读（C4 省回合）：传 ``layers`` 如 ``["enum","price"]``；勿与 ``layer`` 并用
    """
    args = arguments if isinstance(arguments, dict) else {}
    layers_raw = args.get("layers")
    if layers_raw is not None:
        return _read_execution_layers(args)
    parsed = _locate(args, optional={"version_id"})
    if isinstance(parsed, dict) and parsed.get("ok") is False:
        return parsed
    key, layer, folder = parsed
    return _read_one_execution_layer(
        key=key,
        layer=layer,
        folder=folder,
        version_id=str(args.get("version_id") or "").strip().lstrip("v"),
    )


def _normalize_layers_arg(raw: Any) -> List[str] | Dict[str, Any]:
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.replace("，", ",").split(",") if p.strip()]
    elif isinstance(raw, list):
        parts = [str(p).strip() for p in raw if str(p).strip()]
    else:
        return {"ok": False, "error": "layers 须为数组，如 [\"enum\",\"price\"]"}
    if not parts:
        return {"ok": False, "error": "layers 不能为空"}
    bad = [p for p in parts if p not in _LAYERS]
    if bad:
        return {"ok": False, "error": "layer 只能是 enum、price 或 portfolio"}
    # 保序去重
    seen: set[str] = set()
    out: List[str] = []
    for p in parts:
        if p in seen:
            continue
        seen.add(p)
        out.append(p)
    return out


def _read_execution_layers(arguments: Dict[str, Any]) -> Dict[str, Any]:
    allowed = {"key", "layers", "version_id"}
    if set(arguments) - allowed:
        return {"ok": False, "error": "多层读取只接受参数 key、layers、version_id"}
    if "layer" in arguments:
        return {"ok": False, "error": "不要同时传 layer 与 layers"}
    located = _locate_key(arguments, optional={"layers", "version_id"})
    if isinstance(located, dict) and located.get("ok") is False:
        return located
    key, folder = located
    layers = _normalize_layers_arg(arguments.get("layers"))
    if isinstance(layers, dict):
        return layers
    version_hint = str(arguments.get("version_id") or "").strip().lstrip("v")
    bundle: Dict[str, Any] = {}
    notes: List[str] = []
    for layer in layers:
        one = _read_one_execution_layer(
            key=key,
            layer=layer,
            folder=folder,
            version_id=version_hint,
        )
        if not one.get("ok"):
            bundle[layer] = {
                "ok": False,
                "error": str(one.get("error") or "不可读"),
            }
            continue
        # 嵌套里去掉顶层重复 key/note，保留摘要字段
        slim = {
            k: v
            for k, v in one.items()
            if k not in {"ok", "key", "note", "strategy_meta"}
        }
        slim["ok"] = True
        bundle[layer] = slim
        note = str(one.get("note") or "").strip()
        if note:
            notes.append(note)
    ok_any = any(
        isinstance(v, dict) and v.get("ok") for v in bundle.values()
    )
    if not ok_any:
        return {
            "ok": False,
            "key": key,
            "error": "没有可读的执行报告（请检查 layers 与是否已回测）",
            "layers": bundle,
        }
    primary = "price" if "price" in bundle and bundle["price"].get("ok") else layers[0]
    return {
        "ok": True,
        "key": key,
        "layer": primary,
        "layers": bundle,
        "strategy_meta": _strategy_meta(folder),
        "note": (
            "一次读取了多层摘要。解释时只用返回数字；"
            "默认不要再拆成多次 read_execution_report。"
            + ((" " + " ".join(notes[:2])) if notes else "")
        ),
    }


def _read_one_execution_layer(
    *,
    key: str,
    layer: str,
    folder: Path,
    version_id: str = "",
) -> Dict[str, Any]:
    sim_root = folder / "results" / "simulations"
    vid = str(version_id or "").strip().lstrip("v")
    if not vid:
        vid = _latest_main_version(sim_root, layer)
    if not vid or not _safe_version(vid):
        return {
            "ok": False,
            "key": key,
            "error": f"没有可读的{_LAYER_LABEL[layer]}执行报告",
        }
    report_path = sim_root / vid / layer / "overall_report.json"
    if not _inside(folder, report_path) or not report_path.is_file():
        return {
            "ok": False,
            "key": key,
            "error": f"执行报告不存在: strategies/{key}/results/simulations/{vid}/{layer}",
        }
    payload = _read_json(report_path)
    if payload is None:
        return {"ok": False, "key": key, "error": "执行报告无法解析"}
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    period = (
        payload.get("backtest_period")
        if isinstance(payload.get("backtest_period"), dict)
        else {}
    )
    picked = _pick(summary, _fields_for(layer))
    out: Dict[str, Any] = {
        "ok": True,
        "key": key,
        "layer": layer,
        "version_id": vid,
        "period": {
            "start_date": period.get("start_date") or "",
            "end_date": period.get("end_date") or "",
        },
        "summary": picked,
        "strategy_meta": _strategy_meta(folder),
        "path": f"strategies/{key}/results/simulations/{vid}/{layer}/overall_report.json",
        "note": (
            "这是摘要。解释给用户时只用这些数字，不要补充报告里没有的指标。"
            + (
                f" {_layer_presentation_note(layer)}"
                if _layer_presentation_note(layer)
                else ""
            )
        ),
    }
    if layer == "price":
        buckets = _roi_buckets(summary)
        if buckets:
            out["roi_buckets"] = buckets
        params = _settings_snapshot(folder)
        if params:
            out["settings_snapshot"] = params
    return out


def read_attribution_report(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """读一层归因的 report.json 摘要：结论、事实和敏感度前几名。"""
    parsed = _locate(arguments, optional={"group_id"})
    if isinstance(parsed, dict) and parsed.get("ok") is False:
        return parsed
    key, layer, folder = parsed
    group_id = str(arguments.get("group_id") or "").strip()
    attr_root = folder / "results" / "attribution"
    if not group_id:
        group_id = _latest_group(attr_root, layer)
    if not group_id.isdigit():
        return {
            "ok": False,
            "key": key,
            "error": f"没有可读的{_LAYER_LABEL[layer]}归因报告",
        }
    report_path = attr_root / group_id / layer / "report.json"
    if not _inside(folder, report_path) or not report_path.is_file():
        return {
            "ok": False,
            "key": key,
            "error": f"归因报告不存在: strategies/{key}/results/attribution/{group_id}/{layer}",
        }
    payload = _read_json(report_path)
    if payload is None:
        return {"ok": False, "key": key, "error": "归因报告无法解析"}
    meta = _strategy_meta(folder)
    return {
        "ok": True,
        "key": key,
        "display_name": meta.get("display_name") or key,
        "layer": layer,
        "group_id": group_id,
        "baseline_version_id": str(payload.get("baseline_version_id") or ""),
        "analysis_mode": str(payload.get("analysis_mode") or ""),
        "scope_note": str(payload.get("scope_note") or ""),
        "headline": str(payload.get("headline") or ""),
        "sections": _sections(payload.get("sections")),
        "sensitivity_rank": _ranks(payload.get("sensitivity_rank")),
        "sweeps": _compact_sweeps(payload),
        "path": f"strategies/{key}/results/attribution/{group_id}/{layer}/report.json",
        "note": (
            "改进策略时先看结论和敏感度前几名，不要一次改多个参数。"
            f" {template_tool_note('backtest_attribution', extra=metrics_prompt_blurb('backtest_attribution'))}"
        ),
    }


def read_rolling_report(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """读当前主 version 的滚动对照报告。"""
    parsed = parse_strategy_key(arguments, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    out = Strategy.read_rolling_report(key=parsed)
    if not isinstance(out, dict) or not out.get("ok"):
        return out
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return out
    folder, _relative = located
    meta = _strategy_meta(folder)
    stamped = dict(out)
    stamped["display_name"] = meta.get("display_name") or parsed
    return stamped


def _locate_key(arguments: Dict[str, Any], *, optional: set[str]):
    allowed = {"key"} | optional
    if not isinstance(arguments, dict) or not set(arguments) <= allowed:
        names = "、".join(sorted(allowed))
        return {"ok": False, "error": f"只接受参数 {names}"}
    if "key" not in arguments:
        return {"ok": False, "error": "必须提供 key"}
    parsed = parse_strategy_key({"key": arguments.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _relative = located
    if not folder.is_dir():
        return {"ok": False, "error": f"策略不存在: strategies/{parsed}"}
    return parsed, folder


def _locate(arguments: Dict[str, Any], *, optional: set[str]):
    allowed = {"key", "layer"} | optional
    if not isinstance(arguments, dict) or not set(arguments) <= allowed:
        names = "、".join(sorted(allowed))
        return {"ok": False, "error": f"只接受参数 {names}"}
    if "key" not in arguments or "layer" not in arguments:
        return {"ok": False, "error": "必须提供 key 和 layer"}
    layer = str(arguments.get("layer") or "").strip()
    if layer not in _LAYERS:
        return {"ok": False, "error": "layer 只能是 enum、price 或 portfolio"}
    parsed = parse_strategy_key({"key": arguments.get("key")}, only={"key"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _relative = located
    if not folder.is_dir():
        return {"ok": False, "error": f"策略不存在: strategies/{parsed}"}
    return parsed, layer, folder


def _fields_for(layer: str) -> tuple[str, ...]:
    if layer == "enum":
        return ENUM_SUMMARY_FIELDS
    if layer == "price":
        return PRICE_SUMMARY_FIELDS
    return PORTFOLIO_SUMMARY_FIELDS


def _pick(summary: Dict[str, Any], fields: tuple[str, ...]) -> Dict[str, Any]:
    curves = summary.get("curves") if isinstance(summary.get("curves"), dict) else {}
    out: Dict[str, Any] = {}
    for name in fields:
        value = summary.get(name, curves.get(name))
        if value is None or value == "":
            continue
        out[name] = _round(value)
    return out


def _strategy_meta(folder: Path) -> Dict[str, str]:
    settings = _load_settings_dict(folder)
    meta = settings.get("meta") if isinstance(settings.get("meta"), dict) else {}
    name = str(
        meta.get("display_name") or meta.get("name") or meta.get("key") or ""
    ).strip()
    desc = str(meta.get("description") or "").strip()
    out: Dict[str, str] = {}
    if name:
        out["display_name"] = name
    if desc:
        out["description"] = desc
    key = str(meta.get("key") or "").strip()
    if key:
        out["key"] = key
    return out


def _settings_snapshot(folder: Path) -> Dict[str, Any]:
    """Compact knobs for the price-report template「策略配置快照」."""
    settings = _load_settings_dict(folder)
    if not settings:
        return {}
    portfolio = settings.get("portfolio") if isinstance(settings.get("portfolio"), dict) else {}
    allocation = (
        portfolio.get("allocation") if isinstance(portfolio.get("allocation"), dict) else {}
    )
    goal = settings.get("goal") if isinstance(settings.get("goal"), dict) else {}
    snap: Dict[str, Any] = {}
    if portfolio.get("initial_capital") is not None:
        snap["initial_capital"] = portfolio.get("initial_capital")
    max_pos = portfolio.get("max_positions")
    if max_pos is None:
        max_pos = allocation.get("max_portfolio_size")
    if max_pos is not None:
        snap["max_positions"] = max_pos
    if portfolio.get("position_size") is not None:
        snap["position_size"] = portfolio.get("position_size")
    tp = _first_stage_ratio(goal.get("take_profit"))
    sl = _first_stage_ratio(goal.get("stop_loss"))
    if tp is not None:
        snap["take_profit"] = tp
    if sl is not None:
        snap["stop_loss"] = sl
    if goal.get("max_holding_days") is not None:
        snap["max_holding_days"] = goal.get("max_holding_days")
    try:
        from core.modules.market_rules import MarketRules
        from core.modules.strategy.core.engines.portfolio.fee_calculator import (
            FeeCalculator,
        )

        mid = str(settings.get("market_id") or "").strip() or MarketRules.default_market_id()
        fees_calc = FeeCalculator.from_fee_components(
            MarketRules.for_market(mid).fee_components()
        )
        commission = fees_calc.commission_rate
        stamp = fees_calc.stamp_duty_rate
    except Exception:
        commission = None
        stamp = None
    if commission is not None:
        snap["commission"] = commission
    if stamp is not None:
        snap["stamp_tax"] = stamp
    return snap


def _first_stage_ratio(block: Any) -> Any:
    if not isinstance(block, dict):
        return None
    stages = block.get("stages")
    if not isinstance(stages, list) or not stages:
        return None
    first = stages[0] if isinstance(stages[0], dict) else {}
    return first.get("ratio")


def _roi_buckets(summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    labels = summary.get("roi_bucket_labels")
    counts = summary.get("roi_bucket_counts")
    if not isinstance(labels, list) or not isinstance(counts, list):
        return []
    total = sum(int(c) for c in counts if isinstance(c, (int, float)))
    out: List[Dict[str, Any]] = []
    for label, count in zip(labels, counts, strict=False):
        if not isinstance(count, (int, float)) or int(count) <= 0:
            continue
        n = int(count)
        pct = round(100.0 * n / total, 1) if total else 0.0
        out.append({"label": str(label), "count": n, "percentage": pct})
        if len(out) >= 12:
            break
    # Prefer non-empty buckets already; sort by count desc for readability.
    out.sort(key=lambda row: int(row.get("count") or 0), reverse=True)
    return out[:10]


def _load_settings_dict(folder: Path) -> Dict[str, Any]:
    path = folder / "settings.py"
    if not path.is_file():
        return {}
    try:
        from core.infra.discovery import Discovery

        loaded = Discovery.file.load_python_config(path, var_name="settings")
    except Exception:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _sections(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return []
    out: List[Dict[str, Any]] = []
    for name, block in raw.items():
        if not isinstance(block, dict):
            continue
        facts = [str(item) for item in (block.get("facts") or []) if str(item).strip()]
        out.append(
            {
                "name": str(name),
                "question": str(block.get("question") or ""),
                "conclusion": str(block.get("conclusion") or ""),
                "facts": facts[:6],
            }
        )
        if len(out) >= 8:
            break
    return out


def _compact_sweeps(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """取敏感度最高的两档参数，带上取值对照。没有扫描表则空。"""
    sweeps = _payload_list(payload, "sweeps")
    ranks = _payload_list(payload, "sensitivity_rank")
    by_knob = {
        str(item.get("knob") or ""): item
        for item in sweeps
        if isinstance(item, dict) and item.get("knob")
    }
    ordered: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for item in ranks:
        if not isinstance(item, dict):
            continue
        knob = str(item.get("knob") or "")
        sweep = by_knob.get(knob)
        if sweep is None or knob in seen:
            continue
        seen.add(knob)
        ordered.append(_one_sweep_card(sweep, item))
        if len(ordered) >= 2:
            break
    if not ordered:
        for sweep in sweeps:
            if not isinstance(sweep, dict):
                continue
            ordered.append(_one_sweep_card(sweep, {}))
            if len(ordered) >= 2:
                break
    return [card for card in ordered if card.get("rows")]


def _one_sweep_card(sweep: Dict[str, Any], rank: Dict[str, Any]) -> Dict[str, Any]:
    from core.modules.strategy.core.engines.analyzer.steps.campaign.labels import (
        CampaignLabels,
    )

    outcome = str(sweep.get("primary_outcome") or "")
    levels = [row for row in (sweep.get("levels") or []) if isinstance(row, dict)]
    baseline_metric = None
    for level in levels:
        if not level.get("is_baseline"):
            continue
        metrics = level.get("metrics") if isinstance(level.get("metrics"), dict) else {}
        baseline_metric = _maybe_float(metrics.get(outcome))
        break
    rows: List[Dict[str, Any]] = []
    for level in levels[:8]:
        metrics = level.get("metrics") if isinstance(level.get("metrics"), dict) else {}
        metric = _maybe_float(metrics.get(outcome))
        is_baseline = bool(level.get("is_baseline"))
        if is_baseline:
            delta = "当前配置"
        elif metric is None or baseline_metric is None:
            delta = ""
        else:
            delta = CampaignLabels.format_delta(outcome, metric - baseline_metric)
        value = str(level.get("value_label") or "").strip()
        if not value:
            value = CampaignLabels.format_knob(sweep.get("knob"), level.get("value"))
        rows.append(
            {
                "value": value,
                "metric": "" if metric is None else CampaignLabels.format_number(outcome, metric),
                "delta": delta,
                "is_baseline": is_baseline,
            }
        )
    best = sweep.get("best") if isinstance(sweep.get("best"), dict) else {}
    worst = sweep.get("worst") if isinstance(sweep.get("worst"), dict) else {}
    best_metrics = best.get("metrics") if isinstance(best.get("metrics"), dict) else {}
    impact = str(rank.get("impact") or "").strip()
    return {
        "knob": str(sweep.get("knob_label") or rank.get("knob_label") or sweep.get("knob") or ""),
        "outcome": str(sweep.get("primary_outcome_label") or CampaignLabels.outcome_label(outcome)),
        "best": str(best.get("value_label") or rank.get("best_value_label") or ""),
        "worst": str(worst.get("value_label") or ""),
        "best_metric": CampaignLabels.format_number(outcome, best_metrics.get(outcome))
        if best_metrics.get(outcome) is not None
        else "",
        "span": str(sweep.get("span_label") or rank.get("span_label") or ""),
        "impact": impact if impact in {"大", "中", "小"} else "",
        "trend": _sweep_trend(levels, outcome),
        "rows": rows,
    }


def _sweep_trend(levels: List[Dict[str, Any]], outcome: str) -> str:
    numbers: List[float] = []
    for level in levels:
        metrics = level.get("metrics") if isinstance(level.get("metrics"), dict) else {}
        number = _maybe_float(metrics.get(outcome))
        if number is None:
            return ""
        numbers.append(number)
    if len(numbers) < 2:
        return ""
    span = max(numbers) - min(numbers)
    eps = max(abs(span) * 0.02, 1e-9)
    if span <= eps:
        return "几乎不变"
    rising = all(numbers[i] <= numbers[i + 1] + eps for i in range(len(numbers) - 1))
    falling = all(numbers[i] + eps >= numbers[i + 1] for i in range(len(numbers) - 1))
    if rising and not falling:
        return "大致升高"
    if falling and not rising:
        return "大致降低"
    return "看不出单调关系"


def _payload_list(payload: Dict[str, Any], key: str) -> List[Any]:
    raw = payload.get(key)
    if isinstance(raw, list):
        return raw
    nested = payload.get("report")
    if isinstance(nested, dict) and isinstance(nested.get(key), list):
        return nested[key]
    return []


def _maybe_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _ranks(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "rank": item.get("rank"),
                "knob": str(item.get("knob_label") or item.get("knob") or ""),
                "best_value": str(
                    item.get("best_value_label") or item.get("best_value") or ""
                ),
                "span": str(item.get("span_label") or ""),
                "impact": str(item.get("impact") or ""),
            }
        )
        if len(out) >= 5:
            break
    return out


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


def _latest_group(attr_root: Path, layer: str) -> str:
    best = 0
    if not attr_root.is_dir():
        return ""
    for child in attr_root.iterdir():
        if child.name.isdigit() and (child / layer / "report.json").is_file():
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


def _inside(folder: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
    except (OSError, ValueError):
        return False
    return True


def _read_json(path: Path) -> Dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _round(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    return value
