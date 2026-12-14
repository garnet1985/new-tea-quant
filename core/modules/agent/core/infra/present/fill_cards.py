"""用工具结果填显示模版。填不上的格子留着，不编。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from core.modules.agent.core.infra.present.debug_templates import load_display_template

_TABLE_KIND = {
    "data": "数据",
    "map": "对照",
    "cache": "缓存",
    "tmp": "临时",
    "meta": "元数据",
}
_OWNER = {"sys": "系统", "cust": "用户"}
_SCAN_EMPTY = "很遗憾，今天没有发现任何满足您的策略的机会。"
_EXEC_LAYERS = ("enum", "price", "portfolio")
_LAYER_TEMPLATE = {
    "enum": "测试机会盘点报告",
    "price": "测试价格回测报告",
    "portfolio": "测试投资模拟报告",
}
_ATTR_LAYER = {"enum": "机会盘点", "price": "价格回测", "portfolio": "投资模拟"}
_CARD_KINDS = {
    "scan",
    "table",
    "attribution",
    "rolling",
    "contract",
    "market",
    "slice",
    *_EXEC_LAYERS,
}
_FEE_SIDE = {"both": "买卖", "buy": "仅买入", "sell": "仅卖出"}
_PNL_COLOR = {"red_up": "红涨", "green_up": "绿涨"}


def card_facts(tool: str, result: Mapping[str, Any] | None) -> Optional[Dict[str, Any]]:
    """从一次成功的工具结果抽出填卡要用的字段。没有则 ``None``。"""
    payload = result if isinstance(result, Mapping) else {}
    if not payload.get("ok"):
        return None
    name = str(tool or "").strip()
    if name == "read_report" and str(payload.get("kind") or "").strip() == "scan":
        total = payload.get("total_opportunities")
        if not isinstance(total, int) or isinstance(total, bool):
            return None
        return {
            "card": "scan",
            "date": str(payload.get("date") or "").strip(),
            "key": str(payload.get("key") or "").strip(),
            "display_name": str(
                payload.get("display_name") or payload.get("key") or ""
            ).strip(),
            "total_opportunities": total,
        }
    if name == "read_report" and str(payload.get("kind") or "").strip() == "execution":
        if isinstance(payload.get("layers"), Mapping):
            return None
        return layer_facts(
            str(payload.get("layer") or "").strip(),
            payload,
            key=str(payload.get("key") or "").strip(),
            meta=payload.get("strategy_meta")
            if isinstance(payload.get("strategy_meta"), Mapping)
            else {},
        )
    if name == "read_report" and str(payload.get("kind") or "").strip() == "attribution":
        return _attribution_facts(payload)
    if name == "read_report" and str(payload.get("kind") or "").strip() == "rolling":
        return _rolling_facts(payload)
    if name == "read_report" and str(payload.get("kind") or "").strip() == "entity":
        return _named_slice_facts(payload)
    if name == "list_strategy_entities":
        return _listed_slice_facts(payload)
    if name == "describe_data_contract":
        return _contract_facts(payload)
    if name == "describe_market":
        return _market_facts(payload)
    if name == "describe_data_table":
        table_name = str(payload.get("table_name") or "").strip()
        if not table_name:
            return None
        fields = payload.get("fields")
        return {
            "card": "table",
            "table_name": table_name,
            "owner": str(payload.get("owner") or "").strip(),
            "kind": str(payload.get("kind") or "").strip().lower(),
            "primary_key": str(payload.get("primary_key") or "").strip(),
            "fields": [row for row in fields if isinstance(row, Mapping)]
            if isinstance(fields, list)
            else [],
        }
    return None


def layer_facts(
    layer: str,
    body: Mapping[str, Any],
    *,
    key: str = "",
    meta: Mapping[str, Any] | None = None,
) -> Optional[Dict[str, Any]]:
    """一层执行摘要。没有 summary 则不填卡。"""
    name = str(layer or "").strip()
    if name not in _EXEC_LAYERS:
        return None
    summary = body.get("summary") if isinstance(body.get("summary"), Mapping) else {}
    if not summary:
        return None
    period = body.get("period") if isinstance(body.get("period"), Mapping) else {}
    info = meta if isinstance(meta, Mapping) else {}
    return {
        "card": name,
        "key": str(key or body.get("key") or info.get("key") or "").strip(),
        "display_name": str(info.get("display_name") or "").strip(),
        "start_date": str(period.get("start_date") or "").strip(),
        "end_date": str(period.get("end_date") or "").strip(),
        "summary": dict(summary),
    }


def fill_display_card(
    tools_seen: Sequence[Mapping[str, Any]] | None,
) -> Optional[Tuple[str, str]]:
    """最后一组能填的工具结果 → (正文, 种类)。填不了则 ``None``。"""
    chosen: Optional[Mapping[str, Any]] = None
    for row in tools_seen or ():
        if not isinstance(row, Mapping) or not row.get("ok"):
            continue
        facts = row.get("facts")
        if isinstance(facts, Mapping) and facts.get("card") in _CARD_KINDS:
            chosen = facts
    if not chosen:
        return None
    kind = str(chosen.get("card") or "")
    if kind == "scan":
        text = _fill_scan(chosen)
    elif kind == "table":
        text = _fill_table(chosen)
    elif kind == "attribution":
        text = _fill_attribution(chosen)
    elif kind == "rolling":
        text = _fill_rolling(chosen)
    elif kind == "contract":
        text = _fill_contract(chosen)
    elif kind == "market":
        text = _fill_market(chosen)
    elif kind == "slice":
        return _fill_slice_group(tools_seen, chosen)
    else:
        return _fill_execution(tools_seen, str(chosen.get("key") or ""))
    if not text:
        return None
    return text, kind


def _attribution_facts(payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    sweeps = [row for row in (payload.get("sweeps") or []) if isinstance(row, Mapping)]
    sweeps = [row for row in sweeps if row.get("rows")]
    if not sweeps:
        return None
    layer = str(payload.get("layer") or "").strip()
    return {
        "card": "attribution",
        "key": str(payload.get("key") or "").strip(),
        "display_name": str(payload.get("display_name") or payload.get("key") or "").strip(),
        "layer": layer,
        "layer_name": _ATTR_LAYER.get(layer, ""),
        "sweeps": sweeps[:2],
    }


def _rolling_facts(payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    report = payload.get("report") if isinstance(payload.get("report"), Mapping) else {}
    baseline = report.get("baseline") if isinstance(report.get("baseline"), Mapping) else {}
    if not baseline:
        return None
    windows = [row for row in (report.get("windows") or []) if isinstance(row, Mapping)]
    count = report.get("window_count")
    if not isinstance(count, int) or isinstance(count, bool):
        count = len(windows)
    return {
        "card": "rolling",
        "key": str(payload.get("key") or "").strip(),
        "display_name": str(payload.get("display_name") or payload.get("key") or "").strip(),
        "version": str(report.get("parent_version_id") or baseline.get("version_id") or "").strip(),
        "start": str(baseline.get("start") or "").strip(),
        "end": str(baseline.get("end") or "").strip(),
        "window_count": count,
        "baseline": baseline,
        "windows": windows[:6],
    }


def _fill_attribution(facts: Mapping[str, Any]) -> str:
    template = load_display_template("测试归因报告")
    if not template:
        return ""
    sweeps = [row for row in (facts.get("sweeps") or []) if isinstance(row, Mapping)][:2]
    if not sweeps:
        return ""
    text = _apply_identity(template, facts)
    layer_name = str(facts.get("layer_name") or "").strip()
    if layer_name:
        text = text.replace("{机会盘点｜价格回测｜投资模拟}", layer_name)
    layer = str(facts.get("layer") or "").strip()
    if layer:
        text = text.replace("{层路径}", layer)
    blocks = "\n\n".join(_attr_block(sweep) for sweep in sweeps)
    text = _swap_until(text, "#### {参数名}", "#### 结论", blocks)
    top = sweeps[0]
    text = _put(text, "{影响最大参数}", str(top.get("knob") or "").strip())
    text = _put(text, "{主指标}", str(top.get("outcome") or "").strip())
    text = _put(text, "{差异}", str(top.get("span") or "").strip())
    text = _put(text, "{大｜中｜小}", str(top.get("impact") or "").strip())
    text = _put(text, "{较优取值}", str(top.get("best") or "").strip())
    text = _put(text, "{较优结果}", str(top.get("best_metric") or "").strip())
    return text


def _attr_block(sweep: Mapping[str, Any]) -> str:
    knob = str(sweep.get("knob") or "").strip() or "{参数名}"
    outcome = str(sweep.get("outcome") or "").strip() or "{对照指标}"
    lines = [
        f"#### {knob}",
        "",
        f"对照的是 {outcome}",
        "",
        f"| 取值 | {outcome} | 相对当前配置 |",
        "| --- | --- | --- |",
    ]
    for row in sweep.get("rows") or []:
        if not isinstance(row, Mapping):
            continue
        value = str(row.get("value") or "").strip() or "{取值}"
        if row.get("is_baseline"):
            value = f"{value}（当前）"
        metric = str(row.get("metric") or "").strip() or "{结果}"
        delta = str(row.get("delta") or "").strip() or "{变化}"
        lines.append(f"| {value} | {metric} | {delta} |")
    best = str(sweep.get("best") or "").strip() or "{较优取值}"
    worst = str(sweep.get("worst") or "").strip() or "{较差取值}"
    trend = str(sweep.get("trend") or "").strip() or "{大致升高｜大致降低｜几乎不变｜看不出单调关系}"
    lines.extend(["", f"最好 {best}，最差 {worst}。取值变大时，{outcome}{trend}。"])
    return "\n".join(lines)


def _fill_rolling(facts: Mapping[str, Any]) -> str:
    template = load_display_template("测试滚动报告")
    if not template:
        return ""
    baseline = facts.get("baseline") if isinstance(facts.get("baseline"), Mapping) else {}
    windows = [row for row in (facts.get("windows") or []) if isinstance(row, Mapping)]
    text = _apply_identity(template, facts)
    text = _put(text, "{开始日期}", str(facts.get("start") or "").strip())
    text = _put(text, "{结束日期}", str(facts.get("end") or "").strip())
    version = str(facts.get("version") or "").strip()
    count = facts.get("window_count")
    text = text.replace(
        "主版本 {版本}，后面 {窗口数} 段窗口",
        f"主版本 {version or '{版本}'}，后面 {count if isinstance(count, int) else '{窗口数}'} 段窗口",
    )
    rows = [_roll_span(baseline, baseline=True), *[_roll_span(row, baseline=False) for row in windows]]
    text = _swap_table(text, "| 窗口 | 版本 | 长度（天） | 与基准重叠（天） |", rows)
    text = _swap_table(
        text,
        "| 窗口 | 机会数 | 触发股票数 | 时间分散 |",
        [_roll_metrics(baseline, "enum", ("total_opportunities", "trigger_stocks", "cv"), baseline=True)]
        + [_roll_metrics(row, "enum", ("total_opportunities", "trigger_stocks", "cv"), baseline=False) for row in windows],
    )
    text = _swap_table(
        text,
        "| 窗口 | 胜率 | 平均收益率 | 前5笔利润占比 |",
        [_roll_metrics(baseline, "price", ("win_rate", "avg_roi", "top5_trade_profit_share"), baseline=True)]
        + [
            _roll_metrics(row, "price", ("win_rate", "avg_roi", "top5_trade_profit_share"), baseline=False)
            for row in windows
        ],
    )
    text = _swap_table(
        text,
        "| 窗口 | 最大回撤 | 夏普 | 索提诺 | 卡玛 | 账户收益 |",
        [
            _roll_metrics(
                baseline,
                "portfolio",
                ("max_drawdown", "sharpe_ratio", "sortino_ratio", "calmar_ratio", "total_return"),
                baseline=True,
            )
        ]
        + [
            _roll_metrics(
                row,
                "portfolio",
                ("max_drawdown", "sharpe_ratio", "sortino_ratio", "calmar_ratio", "total_return"),
                baseline=False,
            )
            for row in windows
        ],
    )
    notes = []
    for row in [baseline, *windows]:
        label = str(row.get("label") or "").strip() or "{窗口名}"
        conclusion = str(row.get("dispersion_conclusion") or "").strip()
        if conclusion:
            notes.append(f"{label} 时间分散：{conclusion}")
    note_block = "\n".join(notes)
    text = text.replace("{窗口名} 时间分散：{分散结论}", note_block)
    return text


def _roll_span(row: Mapping[str, Any], *, baseline: bool) -> str:
    label = "基准" if baseline else (str(row.get("label") or "").strip() or "{窗口名}")
    version = str(row.get("version_id") or "").strip() or "{版本}"
    length = _plain(row.get("length_days")) or "{天数}"
    if baseline:
        overlap = "—"
    else:
        overlap = _plain(row.get("overlap_days")) or "{重叠天数}"
    return f"| {label} | {version} | {length} | {overlap} |"


def _roll_metrics(
    row: Mapping[str, Any],
    layer: str,
    keys: Sequence[str],
    *,
    baseline: bool,
) -> str:
    label = "基准" if baseline else (str(row.get("label") or "").strip() or "{窗口名}")
    layers = row.get("layers") if isinstance(row.get("layers"), Mapping) else {}
    block = layers.get(layer) if isinstance(layers.get(layer), Mapping) else {}
    cells = [_roll_cell(block.get(key), baseline=baseline) for key in keys]
    return "| " + " | ".join([label, *cells]) + " |"


def _roll_cell(cell: Any, *, baseline: bool) -> str:
    if not isinstance(cell, Mapping):
        return "—"
    style = str(cell.get("style") or "number")
    shown = _roll_num(cell.get("value"), style)
    if baseline or "delta" not in cell or cell.get("delta") is None:
        return shown
    return f"{shown}（{_roll_num(cell.get('delta'), style, signed=True)}）"


def _roll_num(value: Any, style: str, *, signed: bool = False) -> str:
    number = _num(value)
    if number is None:
        return "—"
    sign = "+" if signed and number > 0 else ""
    if style == "count":
        shown = str(int(round(number)))
        return f"{sign}{shown}" if signed else shown
    if style == "ratio":
        return f"{sign}{number * 100:.1f}%"
    if style == "percent":
        return f"{sign}{number:.1f}%"
    return f"{sign}{number:.2f}"


def _swap_until(text: str, start: str, end: str, replacement: str) -> str:
    lines = text.splitlines()
    start_at = next((i for i, line in enumerate(lines) if line.strip() == start), None)
    end_at = next((i for i, line in enumerate(lines) if line.strip() == end), None)
    if start_at is None or end_at is None or end_at <= start_at:
        return text
    return "\n".join([*lines[:start_at], replacement.rstrip("\n"), "", *lines[end_at:]])


def _swap_table(text: str, header: str, rows: Sequence[str] | None) -> str:
    if not rows:
        return text
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == header), None)
    if start is None:
        return text
    end = start + 1
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    body = [header, "| " + " | ".join("---" for _ in header.strip("|").split("|")) + " |", *rows]
    # header split is messy for separator; keep the existing separator line if present
    sep = lines[start + 1] if start + 1 < len(lines) and set(lines[start + 1].replace("|", "").strip()) <= set("-: ") else None
    if sep:
        body = [header, sep, *rows]
    return "\n".join([*lines[:start], *body, *lines[end:]])


def _contract_facts(payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    key = str(payload.get("data_key") or "").strip()
    if not key:
        return None
    return {
        "card": "contract",
        "key": key,
        "display_name": str(payload.get("display_name") or "").strip(),
        "description": str(payload.get("description") or "").strip(),
        "type": str(payload.get("type") or "").strip(),
        "scope": str(payload.get("scope") or "").strip(),
        "custom": bool(payload.get("is_customized")),
        "list_data_key": str(payload.get("list_data_key") or "").strip(),
        "base_time_field": str(payload.get("base_time_field") or "").strip(),
        "entity_keys": [str(item) for item in (payload.get("entity_keys") or []) if str(item).strip()],
        "unique_keys": [str(item) for item in (payload.get("unique_keys") or []) if str(item).strip()],
    }


def _market_facts(payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    market_id = str(payload.get("market_id") or "").strip()
    if not market_id:
        return None
    detail = payload.get("detail") if isinstance(payload.get("detail"), Mapping) else {}
    fees = [row for row in (payload.get("fee_components") or []) if isinstance(row, Mapping)]
    return {
        "card": "market",
        "market_id": market_id,
        "display_name": str(payload.get("name") or "").strip(),
        "description": str(payload.get("description") or "").strip(),
        "calendar": str(payload.get("calendar_market_id") or "").strip(),
        "timezone": str(payload.get("timezone") or "").strip(),
        "currency": str(payload.get("currency") or "").strip(),
        "trading_days": payload.get("trading_days_per_year"),
        "allow_short": payload.get("allow_short"),
        "sell_t": payload.get("sell_restriction_t_plus"),
        "settle_t": payload.get("settlement_t_plus"),
        "min_notional": payload.get("min_notional"),
        "allow_enter_at_limit_up": payload.get("allow_enter_at_limit_up"),
        "allow_exit_at_limit_down": payload.get("allow_exit_at_limit_down"),
        "fees": fees[:8],
        "detail": detail,
    }


def _named_slice_facts(payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    code = str(payload.get("stock_id") or "").strip()
    layers = payload.get("layers") if isinstance(payload.get("layers"), Mapping) else {}
    row = _named_slice_row(code, layers)
    if row is None:
        return None
    return {
        "card": "slice",
        "source": "named",
        "key": str(payload.get("key") or "").strip(),
        "display_name": str(payload.get("display_name") or payload.get("key") or "").strip(),
        "rows": [row],
    }


def _listed_slice_facts(payload: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    layer = str(payload.get("layer") or "").strip()
    entities = [row for row in (payload.get("entities") or []) if isinstance(row, Mapping)]
    if layer not in {"enum", "price"} or not entities:
        return None
    return {
        "card": "slice",
        "source": "list",
        "layer": layer,
        "key": str(payload.get("key") or "").strip(),
        "display_name": str(payload.get("display_name") or payload.get("key") or "").strip(),
        "rows": entities[:12],
    }


def _named_slice_row(code: str, layers: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    if not code:
        return None
    row: Dict[str, Any] = {"code": code, "name": ""}
    enum = layers.get("enum") if isinstance(layers.get("enum"), Mapping) else {}
    price = layers.get("price") if isinstance(layers.get("price"), Mapping) else {}
    portfolio = layers.get("portfolio") if isinstance(layers.get("portfolio"), Mapping) else {}
    hit = False
    if enum and not enum.get("missing"):
        hit = True
        row["enum"] = {"opportunities": enum.get("opportunity_count")}
    if price and not price.get("missing"):
        hit = True
        row["price"] = _price_stats(price.get("investments"), price.get("investment_count"))
    if portfolio and not portfolio.get("missing"):
        hit = True
        row["portfolio"] = {"trades": portfolio.get("event_count")}
    return row if hit else None


def _price_stats(investments: Any, count: Any) -> Dict[str, Any]:
    rows = [item for item in investments if isinstance(item, Mapping)] if isinstance(investments, list) else []
    rois = [_num(item.get("roi") if item.get("roi") is not None else item.get("weighted_roi")) for item in rows]
    rois = [item for item in rois if item is not None]
    holds = [_num(item.get("holding_days")) for item in rows]
    holds = [item for item in holds if item is not None]
    stats: Dict[str, Any] = {"trades": count if count is not None else len(rows)}
    if rois:
        stats["avg_roi"] = sum(rois) / len(rois)
        stats["win_rate"] = sum(1 for item in rois if item > 0) / len(rois)
    if holds:
        stats["hold"] = sum(holds) / len(holds)
    return stats


def _fill_contract(facts: Mapping[str, Any]) -> str:
    template = load_display_template("测试数据契约")
    if not template:
        return ""
    name = str(facts.get("display_name") or "").strip() or "{名称}"
    text = template.replace("{名称}", name)
    text = _put(text, "{key}", str(facts.get("key") or "").strip())
    text = _put(text, "{说明}", str(facts.get("description") or "").strip())
    origin = "自定义" if facts.get("custom") else "系统"
    text = text.replace("{系统｜自定义}", origin)
    timed = str(facts.get("type") or "") == "time_series"
    per_entity = str(facts.get("scope") or "") == "per_entity"
    text = text.replace("时序 {是｜否}", "时序 " + ("是" if timed else "否"))
    text = text.replace("按实体 {是｜否}", "按实体 " + ("是" if per_entity else "否"))
    if timed:
        text = _put(text, "{时间字段}", str(facts.get("base_time_field") or "").strip())
    else:
        text = text.replace("时间字段 {时间字段}。不是时序就没有这一项", "不是时序，没有时间字段")
    entities = "、".join(facts.get("entity_keys") or [])
    unique = "、".join(facts.get("unique_keys") or [])
    text = _put(text, "{实体清单}", str(facts.get("list_data_key") or "").strip())
    text = _put(text, "{身份字段}", entities)
    text = _put(text, "{唯一键}", unique)
    return text


def _fill_market(facts: Mapping[str, Any]) -> str:
    template = load_display_template("测试市场规则")
    if not template:
        return ""
    detail = facts.get("detail") if isinstance(facts.get("detail"), Mapping) else {}
    name = str(facts.get("display_name") or "").strip() or "{名称}"
    text = template.replace("{名称}", name)
    text = _put(text, "{market_id}", str(facts.get("market_id") or "").strip())
    text = _put(text, "{说明}", str(facts.get("description") or "").strip())
    text = _put(text, "{地区}", str(detail.get("location") or "").strip())
    text = _put(text, "{货币}", str(facts.get("currency") or "").strip())
    text = _put(text, "{日历}", str(facts.get("calendar") or "").strip())
    text = _put(text, "{时区}", str(facts.get("timezone") or "").strip())
    color = _PNL_COLOR.get(str(detail.get("pnl_color_rule") or "").strip(), "")
    text = _put(text, "{红涨｜绿涨}", color)
    text = _put(text, "{交易日数}", _plain(facts.get("trading_days")))
    text = _put(text, "{卖出限制}", _plain(facts.get("sell_t")))
    text = _put(text, "{交收}", _plain(facts.get("settle_t")))
    if isinstance(facts.get("allow_short"), bool):
        text = text.replace("{允许｜不允许}", "允许" if facts.get("allow_short") else "不允许")
    text = _put(text, "{最低成交额}", _plain(facts.get("min_notional")))
    text = _put(text, "{涨跌幅}", _pct_ratio(detail.get("default_ratio")))
    if isinstance(facts.get("allow_enter_at_limit_up"), bool):
        text = text.replace(
            "{不能买｜可以买}",
            "可以买" if facts.get("allow_enter_at_limit_up") else "不能买",
        )
    if isinstance(facts.get("allow_exit_at_limit_down"), bool):
        text = text.replace(
            "{不能卖｜可以卖}",
            "可以卖" if facts.get("allow_exit_at_limit_down") else "不能卖",
        )
    text = _swap_table(
        text,
        "| 开始 | 结束 |",
        [
            f"| {row.get('start') or '{开盘}'} | {row.get('end') or '{收盘}'} |"
            for row in (detail.get("segments") or [])
            if isinstance(row, Mapping)
        ] or None,
    )
    text = _swap_table(
        text,
        "| 板块 | 怎么认 | 幅度 |",
        [
            f"| {row.get('name') or '{板块}'} | {row.get('pattern') or '{代码规则}'} | {_pct_ratio(row.get('ratio')) or '{幅度}'} |"
            for row in (detail.get("amplitude_rules") or [])
            if isinstance(row, Mapping)
        ] or None,
    )
    text = _put(text, "{最小手数}", _plain(detail.get("default_min_lot")))
    text = _put(text, "{步进}", _plain(detail.get("default_lot_step")))
    text = _swap_table(
        text,
        "| 板块 | 怎么认 | 最少 | 步进 |",
        [
            f"| {row.get('name') or '{板块}'} | {row.get('pattern') or '{代码规则}'} | {_plain(row.get('min_lot')) or '{最少}'} | {_plain(row.get('lot_step')) or '{步进}'} |"
            for row in (detail.get("lot_rules") or [])
            if isinstance(row, Mapping)
        ] or None,
    )
    text = _swap_table(
        text,
        "| 费用 | 方向 | 费率 | 最低 |",
        [_fee_row(row) for row in (facts.get("fees") or []) if isinstance(row, Mapping)] or None,
    )
    text = _swap_table(
        text,
        "| 分层 | 怎么认 |",
        [
            f"| {row.get('name') or '{分层}'} | {row.get('pattern') or '{代码规则}'} |"
            for row in (detail.get("strata") or [])
            if isinstance(row, Mapping)
        ] or None,
    )
    return text


def _fee_row(row: Mapping[str, Any]) -> str:
    name = str(row.get("description") or row.get("name") or row.get("id") or "").strip() or "{费用}"
    side = _FEE_SIDE.get(str(row.get("side") or "").strip(), "{买卖｜仅买入｜仅卖出}")
    rate = _fee_rate(row.get("rate")) or "{费率}"
    minimum = _plain(row.get("min_amount")) or "{最低}"
    return f"| {name} | {side} | {rate} | {minimum} |"


def _fill_slice_group(
    tools_seen: Sequence[Mapping[str, Any]] | None,
    chosen: Mapping[str, Any],
) -> Optional[Tuple[str, str]]:
    if str(chosen.get("source") or "") == "list":
        text = _fill_listed_slice(chosen)
        return (text, "slice") if text else None
    key = str(chosen.get("key") or "")
    rows: List[Dict[str, Any]] = []
    display = ""
    for item in tools_seen or ():
        if not isinstance(item, Mapping) or not item.get("ok"):
            continue
        facts = item.get("facts")
        if not isinstance(facts, Mapping) or facts.get("card") != "slice":
            continue
        if str(facts.get("source") or "") != "named":
            continue
        if key and str(facts.get("key") or "") != key:
            continue
        display = str(facts.get("display_name") or display)
        for row in facts.get("rows") or []:
            if isinstance(row, Mapping):
                rows.append(dict(row))
    if not rows:
        return None
    parts = []
    for layer, template_name in (
        ("enum", "测试机会盘点个股"),
        ("price", "测试价格回测个股"),
        ("portfolio", "测试投资模拟个股"),
    ):
        kept = [row for row in rows if isinstance(row.get(layer), Mapping)]
        if not kept:
            continue
        text = _fill_named_slice(template_name, layer, key, display, kept)
        if text:
            parts.append(text)
    if not parts:
        return None
    return "\n\n".join(parts), "slice"


def _fill_listed_slice(facts: Mapping[str, Any]) -> str:
    layer = str(facts.get("layer") or "")
    template_name = "测试机会盘点个股" if layer == "enum" else "测试价格回测个股"
    template = load_display_template(template_name)
    if not template:
        return ""
    rows = [row for row in (facts.get("rows") or []) if isinstance(row, Mapping)]
    text = template.replace("您点名的", "这次列出的")
    text = _apply_identity(text, facts)
    text = _put(text, "{股票数}", str(len(rows)))
    if layer == "enum":
        body = [
            _enum_slice_row(row) for row in rows
        ]
        text = _swap_table(text, "| 代码 | 名称 | 机会数 | 完成率 | 平均间隔 |", body)
        total = sum(_int(row.get("opportunities")) or 0 for row in rows)
        hit = sum(1 for row in rows if (_int(row.get("opportunities")) or 0) > 0)
        text = _put(text, "{机会总数}", str(total))
        text = _put(text, "{有机会只数}", str(hit))
        text = _put(text, "{没有机会只数}", str(len(rows) - hit))
    else:
        text = _swap_table(
            text,
            "| 代码 | 名称 | 交易笔数 | 平均每笔 | 胜率 | 平均持有 | 到期占比 |",
            [_price_slice_row(row) for row in rows],
        )
        total = sum(_int(row.get("total_investments")) or 0 for row in rows)
        text = _put(text, "{交易笔数}", str(total))
    return text


def _fill_named_slice(
    template_name: str,
    layer: str,
    key: str,
    display: str,
    rows: Sequence[Mapping[str, Any]],
) -> str:
    template = load_display_template(template_name)
    if not template:
        return ""
    text = _apply_identity(template, {"key": key, "display_name": display})
    text = _put(text, "{股票数}", str(len(rows)))
    if layer == "enum":
        text = _swap_table(
            text,
            "| 代码 | 名称 | 机会数 | 完成率 | 平均间隔 |",
            [
                f"| {row.get('code') or '{代码}'} | {row.get('name') or '{名称}'} | {_plain((row.get('enum') or {}).get('opportunities')) or '{机会数}'} | {{完成率}} | {{间隔天数}} |"
                for row in rows
            ],
        )
        total = sum(_int((row.get("enum") or {}).get("opportunities")) or 0 for row in rows)
        hit = sum(1 for row in rows if (_int((row.get("enum") or {}).get("opportunities")) or 0) > 0)
        text = _put(text, "{机会总数}", str(total))
        text = _put(text, "{有机会只数}", str(hit))
        text = _put(text, "{没有机会只数}", str(max(0, len(rows) - hit)))
    elif layer == "price":
        text = _swap_table(
            text,
            "| 代码 | 名称 | 交易笔数 | 平均每笔 | 胜率 | 平均持有 | 到期占比 |",
            [_named_price_row(row) for row in rows],
        )
        total = sum(_int((row.get("price") or {}).get("trades")) or 0 for row in rows)
        text = _put(text, "{交易笔数}", str(total))
    else:
        text = _swap_table(
            text,
            "| 代码 | 名称 | 成交笔数 | 盈亏 | 胜率 |",
            [
                f"| {row.get('code') or '{代码}'} | {row.get('name') or '{名称}'} | {_plain((row.get('portfolio') or {}).get('trades')) or '{成交笔数}'} | {{盈亏}} | {{胜率}} |"
                for row in rows
            ],
        )
    return text


def _enum_slice_row(row: Mapping[str, Any]) -> str:
    code = str(row.get("entity_id") or "").strip() or "{代码}"
    name = str(row.get("stock_name") or "").strip() or "{名称}"
    count = _plain(row.get("opportunities")) or "{机会数}"
    done = _pct_points(row.get("completion_rate")) or "{完成率}"
    gap = _plain(row.get("avg_gap_days")) or "{间隔天数}"
    return f"| {code} | {name} | {count} | {done} | {gap} |"


def _price_slice_row(row: Mapping[str, Any]) -> str:
    code = str(row.get("entity_id") or "").strip() or "{代码}"
    name = str(row.get("stock_name") or "").strip() or "{名称}"
    trades = _plain(row.get("total_investments")) or "{交易笔数}"
    avg = _pct_ratio(row.get("avg_roi")) or "{平均每笔}"
    win = _pct_points(row.get("win_rate")) or "{胜率}"
    hold = _plain(row.get("avg_duration_in_days")) or "{平均持仓}"
    expired = _pct_points(row.get("expiration_ratio")) or "{到期占比}"
    return f"| {code} | {name} | {trades} | {avg} | {win} | {hold} | {expired} |"


def _named_price_row(row: Mapping[str, Any]) -> str:
    stats = row.get("price") if isinstance(row.get("price"), Mapping) else {}
    code = str(row.get("code") or "").strip() or "{代码}"
    name = str(row.get("name") or "").strip() or "{名称}"
    trades = _plain(stats.get("trades")) or "{交易笔数}"
    avg = _pct_ratio(stats.get("avg_roi")) or "{平均每笔}"
    win = _pct_ratio(stats.get("win_rate")) or "{胜率}"
    hold = _plain(stats.get("hold")) or "{平均持仓}"
    return f"| {code} | {name} | {trades} | {avg} | {win} | {hold} | {{到期占比}} |"


def _fill_scan(facts: Mapping[str, Any]) -> str:
    total = facts.get("total_opportunities")
    if not isinstance(total, int) or isinstance(total, bool):
        return ""
    if total == 0:
        return f"## 扫描报告\n\n{_SCAN_EMPTY}"
    template = load_display_template("测试扫描报告")
    if not template:
        return ""
    date = str(facts.get("date") or "").strip() or "{扫描日期}"
    name = str(facts.get("display_name") or facts.get("key") or "").strip() or "{策略名}"
    text = template.replace("{扫描日期}", date)
    text = text.replace("{M}", "1")
    text = text.replace("{N}", str(total))
    text = text.replace("| {策略名} | {机会总数} |", f"| {name} | {total} |")
    return text


def _fill_table(facts: Mapping[str, Any]) -> str:
    template = load_display_template("测试数据表")
    if not template:
        return ""
    name = str(facts.get("table_name") or "").strip() or "{表名}"
    owner = _OWNER.get(str(facts.get("owner") or "").strip(), "{系统｜用户}")
    kind = _TABLE_KIND.get(str(facts.get("kind") or "").strip(), "{数据｜对照｜缓存｜临时｜元数据}")
    primary = str(facts.get("primary_key") or "").strip() or "{主键}"
    text = template.replace("{表名}", name)
    text = text.replace("{系统｜用户}", owner)
    text = text.replace("{数据｜对照｜缓存｜临时｜元数据}", kind)
    text = text.replace("{主键}", primary)
    return _replace_field_rows(text, facts.get("fields"))


def _replace_field_rows(template: str, fields: Any) -> str:
    rows = fields if isinstance(fields, list) else []
    if not rows:
        return template
    lines = template.split("\n")
    start = None
    for index, line in enumerate(lines):
        if line.strip() == "| 字段 | 类型 | 可空 | 说明 |":
            start = index
            break
    if start is None or start + 1 >= len(lines):
        return template
    end = start + 2
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    body = [
        f"| {_cell(row.get('name'), '{字段}')} | {_cell(row.get('type'), '{类型}')} | {_nullable(row.get('nullable'))} | {_cell(row.get('description'), '{说明}')} |"
        for row in rows
        if isinstance(row, Mapping)
    ]
    if not body:
        return template
    return "\n".join([*lines[: start + 2], *body, *lines[end:]])


def _fill_execution(
    tools_seen: Sequence[Mapping[str, Any]] | None,
    key: str,
) -> Optional[Tuple[str, str]]:
    layers: Dict[str, Mapping[str, Any]] = {}
    for row in tools_seen or ():
        if not isinstance(row, Mapping) or not row.get("ok"):
            continue
        facts = row.get("facts")
        if not isinstance(facts, Mapping):
            continue
        card = str(facts.get("card") or "")
        if card not in _EXEC_LAYERS:
            continue
        if key and str(facts.get("key") or "") != key:
            continue
        layers[card] = facts
    if not layers:
        return None
    if set(layers) == set(_EXEC_LAYERS):
        text = _fill_bundle(layers)
        return (text, "strategy") if text else None
    price = _summary(layers["price"]) if "price" in layers else {}
    parts = [
        _fill_one_layer(name, layers[name], price if name == "portfolio" else None)
        for name in _EXEC_LAYERS
        if name in layers
    ]
    parts = [part for part in parts if part]
    if not parts:
        return None
    kind = next(iter(layers)) if len(layers) == 1 else "execution"
    return "\n\n".join(parts), kind


def _fill_bundle(layers: Mapping[str, Mapping[str, Any]]) -> str:
    template = load_display_template("测试策略回测报告")
    if not template:
        return ""
    sections = _split_h2(template)
    filled = []
    for title, body in sections:
        if "机会盘点" in title:
            body = _apply_enum(body, layers["enum"])
        elif "价格" in title:
            body = _apply_price(body, layers["price"])
        elif "资金" in title or "投资模拟" in title:
            body = _apply_portfolio(body, layers["portfolio"], _summary(layers["price"]))
        else:
            body = _apply_identity(body, layers["enum"])
            body = _put(body, "{股票数}", _plain(_summary(layers["enum"]).get("total_stocks")))
        filled.append(f"## {title}\n\n{body}".rstrip())
    return "\n\n".join(filled)


def _fill_one_layer(
    layer: str,
    facts: Mapping[str, Any],
    price: Mapping[str, Any] | None = None,
) -> str:
    template = load_display_template(_LAYER_TEMPLATE[layer])
    if not template:
        return ""
    sections = _split_h2(template)
    filled = []
    for title, body in sections:
        if layer == "enum":
            body = _apply_enum(body, facts)
        elif layer == "price":
            body = _apply_price(body, facts)
        else:
            body = _apply_portfolio(body, facts, price)
        filled.append(f"## {title}\n\n{body}".rstrip())
    return "\n\n".join(filled)


def _apply_enum(body: str, facts: Mapping[str, Any]) -> str:
    summary = _summary(facts)
    text = _apply_identity(body, facts)
    text = _put(text, "{股票数}", _plain(summary.get("total_stocks")))
    text = _put(text, "{机会总数}", _plain(summary.get("total_opportunities")))
    text = _put(text, "{分布结论}", _text(summary.get("dispersion_conclusion")))
    text = _put(text, "{每股机会}", _plain(summary.get("avg_per_stock")))
    text = _put(text, "{间隔天数}", _plain(summary.get("mean_gap")))
    text = _put(text, "{大部分｜少数｜没有}", _coverage(summary))
    text = _put(text, "{较为平均地分布在大部分股票中｜集中在极少数的股票里}", _stock_spread(summary))
    text = _put(text, "{较集中的几个时间段｜较为均匀地分布在时间线上}", _time_spread(summary))
    return _strip_bars(text)


def _apply_price(body: str, facts: Mapping[str, Any]) -> str:
    summary = _summary(facts)
    text = _apply_identity(body, facts)
    text = _put(text, "{股票数}", _plain(summary.get("stocks_have_opportunities")))
    text = _put(text, "{交易笔数}", _plain(summary.get("total_investments")))
    text = _put(text, "{年化收益}", _pct_ratio(summary.get("annual_return")))
    text = _put(text, "{胜率}", _pct_points(summary.get("win_rate")))
    text = _put(text, "{盈亏结论}", _text(summary.get("roi_conclusion")))
    text = _put(text, "{平均每笔}", _pct_ratio(summary.get("avg_roi")))
    text = _put(text, "{平均持仓}", _plain(summary.get("avg_duration_in_days")))
    text = _put(text, "{盈亏中位数}", _pct_ratio(summary.get("roi_p50")))
    text = _put(text, "{较差端}", _pct_ratio(summary.get("roi_p10")))
    text = _put(text, "{较好端}", _pct_ratio(summary.get("roi_p90")))
    text = _put(text, "{偏强｜一般｜偏弱｜这段没赚到}", _price_strength(summary))
    text = _put(text, "{占多数｜和亏的差不多｜占少数}", _win_side(summary))
    text = _put(text, "{超短｜短｜中｜长}", _hold_style(summary))
    return _price_bars(text, summary)


def _apply_portfolio(body: str, facts: Mapping[str, Any], price: Mapping[str, Any] | None = None) -> str:
    summary = _summary(facts)
    text = _apply_identity(body, facts)
    text = _put(text, "{初始资金}", _money(summary.get("initial_capital")))
    text = _put(text, "{期末权益}", _money(summary.get("final_total_equity")))
    text = _put(text, "{总收益}", _pct_ratio(summary.get("total_return")))
    text = _put(text, "{最大回撤}", _pct_ratio(summary.get("max_drawdown")))
    text = _put(text, "{资金利用率}", _pct_points(summary.get("capital_utilization_ratio_pct")))
    text = _put(text, "{平均持仓数}", _plain(summary.get("average_open_positions")))
    text = _put(text, "{成交笔数}", _plain(summary.get("total_trades")))
    text = _put(text, "{胜率}", _pct_ratio(summary.get("win_rate")))
    text = _put(text, "{赚了｜大致持平｜亏了}", _versus_price(summary, price or {}))
    text = _put(text, "{经常闲着｜大部分时间都在场里}", _capital_presence(summary))
    text = _put(text, "{还能接受｜比较刺眼}", _drawdown_feel(summary))
    return text


def _apply_identity(body: str, facts: Mapping[str, Any]) -> str:
    name = str(facts.get("display_name") or facts.get("key") or "").strip()
    key = str(facts.get("key") or "").strip()
    text = _put(body, "{策略名}", name)
    text = _put(text, "{key}", key)
    text = _put(text, "{开始日期}", str(facts.get("start_date") or "").strip())
    text = _put(text, "{结束日期}", str(facts.get("end_date") or "").strip())
    return text


def _price_bars(text: str, summary: Mapping[str, Any]) -> str:
    win = _int(summary.get("total_win_investments"))
    loss = _int(summary.get("total_loss_investments"))
    if win is None or loss is None or win + loss <= 0:
        return _strip_bars(text)
    width = round(win / (win + loss) * 100)
    return _replace_bars(
        text,
        [("赚的交易", width), ("亏的交易", 100 - width)],
    )


def _split_h2(template: str) -> List[Tuple[str, str]]:
    sections: List[Tuple[str, str]] = []
    title = ""
    buf: List[str] = []
    for line in template.splitlines():
        if line.startswith("## "):
            if title:
                sections.append((title, "\n".join(buf).strip("\n")))
            title = line[3:].strip()
            buf = []
            continue
        buf.append(line)
    if title:
        sections.append((title, "\n".join(buf).strip("\n")))
    return sections


def _strip_bars(text: str) -> str:
    kept = [line for line in text.splitlines() if not line.startswith("::bar ")]
    return "\n".join(kept)


def _replace_bars(text: str, bars: Sequence[Tuple[str, int]]) -> str:
    lines: List[str] = []
    source = text.splitlines()
    index = 0
    placed = False
    while index < len(source):
        if source[index].startswith("::bar "):
            while index < len(source) and source[index].startswith("::bar "):
                index += 1
            if not placed:
                lines.extend(f"::bar {label} | {width}" for label, width in bars)
                placed = True
            continue
        lines.append(source[index])
        index += 1
    return "\n".join(lines)


def _summary(facts: Mapping[str, Any]) -> Mapping[str, Any]:
    summary = facts.get("summary")
    return summary if isinstance(summary, Mapping) else {}


def _put(text: str, slot: str, value: str) -> str:
    if not value:
        return text
    return text.replace(slot, value)


def _text(value: Any) -> str:
    if value is None or isinstance(value, (int, float, bool)):
        return ""
    return str(value).strip()


def _num(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: Any) -> Optional[int]:
    number = _num(value)
    if number is None:
        return None
    return int(round(number))


def _plain(value: Any) -> str:
    number = _num(value)
    if number is None:
        return ""
    if abs(number - round(number)) < 1e-6:
        return str(int(round(number)))
    return f"{number:.2f}".rstrip("0").rstrip(".")


def _pct_ratio(value: Any) -> str:
    number = _num(value)
    if number is None:
        return ""
    return f"{number * 100:.1f}%"


def _pct_points(value: Any) -> str:
    number = _num(value)
    if number is None:
        return ""
    return f"{number:.1f}%"


def _fee_rate(value: Any) -> str:
    number = _num(value)
    if number is None:
        return ""
    pct = number * 100
    if abs(pct) < 1:
        return f"{pct:.2f}%"
    return f"{pct:.1f}%"


def _money(value: Any) -> str:
    number = _num(value)
    if number is None:
        return ""
    if abs(number - round(number)) < 1e-6:
        return f"{int(round(number)):,}"
    return f"{number:,.2f}"


def _coverage(summary: Mapping[str, Any]) -> str:
    """机会覆盖：没有机会，或触发比例过半为大部分，否则为少数。"""
    total = _int(summary.get("total_opportunities"))
    if total == 0:
        return "没有"
    ratio = _num(summary.get("trigger_ratio"))
    if ratio is None:
        return ""
    if ratio <= 0:
        return "没有"
    if ratio >= 0.5:
        return "大部分"
    return "少数"


def _stock_spread(summary: Mapping[str, Any]) -> str:
    """股票是否集中。中间一带两句都不贴，留空。"""
    ratio = _num(summary.get("trigger_ratio"))
    if ratio is None or ratio <= 0:
        return ""
    if ratio >= 0.5:
        return "较为平均地分布在大部分股票中"
    if ratio < 0.2:
        return "集中在极少数的股票里"
    return ""


def _time_spread(summary: Mapping[str, Any]) -> str:
    """时间分散沿用报告已有的三档：均匀、中等聚集、较集中。中等不硬套。"""
    text = _text(summary.get("dispersion_conclusion"))
    if text == "均匀":
        return "较为均匀地分布在时间线上"
    if text == "较集中":
        return "较集中的几个时间段"
    return ""


def _price_strength(summary: Mapping[str, Any]) -> str:
    """年化不赚就是没赚到。其余用盈亏分布已有的结论，没有就不选。"""
    annual = _num(summary.get("annual_return"))
    if annual is not None and annual <= 0:
        return "这段没赚到"
    known = {
        "偏正且集中": "偏强",
        "中位偏正": "一般",
        "偏负且集中": "偏弱",
    }
    return known.get(_text(summary.get("roi_conclusion")), "")


def _win_side(summary: Mapping[str, Any]) -> str:
    """胜率已是百分数。45 到 55 算差不多。"""
    rate = _num(summary.get("win_rate"))
    if rate is None:
        win = _int(summary.get("total_win_investments"))
        loss = _int(summary.get("total_loss_investments"))
        if win is None or loss is None or win + loss <= 0:
            return ""
        rate = win / (win + loss) * 100.0
    if rate >= 55:
        return "占多数"
    if rate <= 45:
        return "占少数"
    return "和亏的差不多"


def _hold_style(summary: Mapping[str, Any]) -> str:
    """按平均持有天数：5 天内超短，20 天内短，60 天内中，更长为长。"""
    days = _num(summary.get("avg_duration_in_days"))
    if days is None or days <= 0:
        return ""
    if days <= 5:
        return "超短"
    if days <= 20:
        return "短"
    if days <= 60:
        return "中"
    return "长"


def _versus_price(summary: Mapping[str, Any], price: Mapping[str, Any]) -> str:
    """账户总收益对照价格回测的平均每笔。相差不超过 2 个百分点算大致持平。"""
    capital = _num(summary.get("total_return"))
    baseline = _num(price.get("avg_roi"))
    if capital is None or baseline is None:
        return ""
    delta = capital - baseline
    if abs(delta) <= 0.02:
        return "大致持平"
    return "赚了" if delta > 0 else "亏了"


def _capital_presence(summary: Mapping[str, Any]) -> str:
    """资金利用率已是百分数。不到一半算经常闲着。"""
    util = _num(summary.get("capital_utilization_ratio_pct"))
    if util is None:
        return ""
    if util >= 50:
        return "大部分时间都在场里"
    return "经常闲着"


def _drawdown_feel(summary: Mapping[str, Any]) -> str:
    """最大回撤达到 20% 算比较刺眼。"""
    drawdown = _num(summary.get("max_drawdown"))
    if drawdown is None:
        return ""
    if drawdown >= 0.2:
        return "比较刺眼"
    return "还能接受"


def _nullable(value: Any) -> str:
    if value is True:
        return "是"
    if value is False:
        return "否"
    return "{是｜否}"


def _cell(value: Any, slot: str) -> str:
    text = str(value or "").strip()
    return text or slot
