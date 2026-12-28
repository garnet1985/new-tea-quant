"""决策者 ``info``：截至 D 的最近 N 根开市日（K 线 + 策略声明指标）。

本文件:
- load_info_table: 懒加载；小 LRU 缓存在引擎侧
  边界: 窗口右端含 D；不写 session.json；图画留给 UI
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.strategy.core.engines.decision_maker.data_class import LoadBars

logger = logging.getLogger(__name__)

DEFAULT_N = 60
MAX_N = 252
OHLCV = ("date", "bar_time", "open", "high", "low", "close", "volume")
# K 线行里常带、但不是策略指标的字段（勿当 overlay 画上主图）
_BAR_META_KEYS = frozenset(
    {
        "amount",
        "turnover",
        "turnover_rate",
        "turnover_value",
        "pre_close",
        "preclose",
        "change",
        "pct_chg",
        "pct_change",
        "factor",
        "adj_factor",
        "hfq_factor",
        "qfq_factor",
        "code",
        "ts_code",
        "symbol",
        "name",
        "entity_id",
        "stock_id",
    }
)


def parse_info_args(tokens: Sequence[str]) -> Tuple[str, int, Optional[List[str]]]:
    """``<id|code> [N] [col,col]`` → target, N, keep columns or None=default."""
    parts = [str(x).strip() for x in tokens if str(x).strip()]
    if not parts:
        raise ValueError("用法: info <编号|代码> [N] [字段,...]")
    target = parts[0]
    n = DEFAULT_N
    keep: Optional[List[str]] = None
    rest = parts[1:]
    if rest and rest[0].isdigit():
        n = int(rest[0])
        rest = rest[1:]
    if rest:
        joined = ",".join(rest)
        keep = [item.strip() for item in joined.split(",") if item.strip()]
    n = max(1, min(int(n), MAX_N))
    return target, n, keep


def declared_indicator_fields(indicators_cfg: Optional[Dict[str, Any]]) -> List[str]:
    """从 ``settings.data.base.indicators`` 推出配置期可确定的列名。"""
    from core.modules.indicator import field_naming

    return field_naming.declared_field_names(indicators_cfg)


def _apply_indicators(
    rows: List[Dict[str, Any]],
    indicators_cfg: Dict[str, Any],
) -> List[str]:
    """写入指标列，返回实际落盘的字段名（供列发现，避免扫到 amount 等行情元数据）。"""
    if not rows or not indicators_cfg:
        return []
    from core.modules.indicator import Indicator, field_naming

    try:
        batch = Indicator.compute_batch(rows, indicators_cfg)
        return field_naming.apply_batch_to_rows(rows, batch)
    except (TypeError, ValueError, KeyError) as exc:
        logger.debug("决策者指标计算跳过: %s", exc)
        return []


def _discover_indicator_columns(
    window: Sequence[Dict[str, Any]],
    declared: Sequence[str],
    written: Sequence[str],
) -> List[str]:
    """只收声明指标 + compute 实际写入列；不扫整行（否则 amount 会当 overlay）。"""
    ohlcv = set(OHLCV)
    ordered: List[str] = []
    seen = set()
    for col in list(declared) + list(written):
        key = str(col or "").strip()
        if not key or key in seen or key in ohlcv or key in _BAR_META_KEYS:
            continue
        if any(key in row for row in window):
            ordered.append(key)
            seen.add(key)
    return ordered


def _bar_stamp(row: Any) -> str:
    if not isinstance(row, dict):
        return ""
    return str(row.get("bar_time") or row.get("date") or "").strip()


def load_info_table(
    *,
    entity_id: str,
    as_of: str,
    n: int,
    keep: Optional[Sequence[str]],
    indicators_cfg: Optional[Dict[str, Any]],
    load_bars: LoadBars,
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """返回 (columns, rows)。rows 按事件戳升序，右端为 as-of。"""
    eid = str(entity_id or "").strip()
    cutoff = str(as_of or "").strip()
    width = max(1, min(int(n), MAX_N))
    warmup = 252
    bars = list(load_bars(eid, cutoff, width + warmup) or [])
    bars = [row for row in bars if _bar_stamp(row) and _bar_stamp(row) <= cutoff]
    bars.sort(key=_bar_stamp)
    written: List[str] = []
    if indicators_cfg:
        written = _apply_indicators(bars, dict(indicators_cfg))
    window = bars[-width:] if len(bars) > width else bars
    declared = declared_indicator_fields(indicators_cfg)
    time_col = (
        "bar_time"
        if any(str(row.get("bar_time") or "").strip() for row in window)
        else "date"
    )
    if keep:
        cols = [time_col]
        for col in keep:
            key = str(col).strip()
            if key in {time_col, "date", "bar_time"} and key != time_col:
                continue
            if key == time_col:
                continue
            if key not in cols:
                cols.append(key)
    else:
        ind_cols = _discover_indicator_columns(window, declared, written)
        cols = [
            c
            for c in OHLCV
            if c == time_col or (c not in {"date", "bar_time"} and any(c in row for row in window))
        ]
        if time_col not in cols:
            cols.insert(0, time_col)
        for col in ind_cols:
            if col not in cols:
                cols.append(col)
    slim: List[Dict[str, Any]] = []
    for row in window:
        item = {col: row.get(col) for col in cols}
        raw = row.get("raw")
        if isinstance(raw, dict) and raw:
            kept: Dict[str, Any] = {}
            if "close" in raw:
                kept["close"] = raw.get("close")
            if "pre_close" in raw:
                kept["pre_close"] = raw.get("pre_close")
            if kept:
                item["raw"] = kept
        slim.append(item)
    return cols, slim


def default_load_bars(
    entity_id: str,
    as_of: str,
    limit: int,
    *,
    data_key: str = "",
) -> List[Dict[str, Any]]:
    """经 data_contract 取 K（as_of 及以前最近 limit 根）；``data_key`` 通常为 base。"""
    from core.modules.data_contract.contracts import DATA_KEY
    from core.modules.strategy.core.helpers.kline_contract import load_kline_rows

    stamp = str(as_of or "").strip()
    sid = str(entity_id or "").strip()
    if not sid or not stamp:
        return []
    n = int(limit) if limit else 0
    if n <= 0:
        return []
    key = str(data_key or "").strip() or DATA_KEY.STOCK_KLINE_DAILY
    # loader：start + amount + direction=-1 → 截止 start 的最近 N 根
    out = load_kline_rows(
        sid,
        data_key=key,
        start=stamp,
        amount=n,
        direction=-1,
    )
    out.sort(key=_bar_stamp)
    return out


__all__ = [
    "DEFAULT_N",
    "MAX_N",
    "declared_indicator_fields",
    "default_load_bars",
    "load_info_table",
    "parse_info_args",
]
