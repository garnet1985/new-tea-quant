"""
ST / *ST 简称解析与时段判定（与数据源无关，供 core 与 handler 共用）。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from core.infra.utils import Utils

ST_LEVEL_STAR_ST = "STAR_ST"
ST_LEVEL_S_STAR_ST = "S_STAR_ST"
ST_LEVEL_SST = "SST"
ST_LEVEL_ST = "ST"

ALL_ST_LEVELS = (
    ST_LEVEL_STAR_ST,
    ST_LEVEL_S_STAR_ST,
    ST_LEVEL_SST,
    ST_LEVEL_ST,
)


_BARE_NAME_PREFIXES = ("退市", "S*ST", "SST", "*ST", "ST")
_BARE_NAME_PAREN_SUFFIXES = ("(退市)", "(退)", "（退市）", "（退）")


def classify_st_level(name: str) -> Optional[str]:
    raw = (name or "").strip()
    if not raw:
        return None
    if raw.startswith("*ST"):
        return ST_LEVEL_STAR_ST
    if raw.startswith("S*ST"):
        return ST_LEVEL_S_STAR_ST
    if raw.startswith("SST"):
        return ST_LEVEL_SST
    if raw.startswith("ST"):
        return ST_LEVEL_ST
    return None


def bare_stock_name(name: str) -> str:
    """去掉简称上的 ST / *ST / 退市 标记，留下稳定名。

    Tushare 摘牌后常见 ``*ST吉药(退)``、``工智退``、``退市华业`` 三种写法。
    """
    text = str(name or "").strip()
    if not text:
        return ""
    upper = text.upper()
    for prefix in _BARE_NAME_PREFIXES:
        needle = prefix.upper()
        if upper.startswith(needle):
            text = text[len(prefix) :].strip()
            upper = text.upper()
            break
    for suffix in _BARE_NAME_PAREN_SUFFIXES:
        if text.endswith(suffix):
            text = text[: -len(suffix)].strip()
            break
    if len(text) > 1 and text.endswith("退"):
        text = text[:-1].strip()
    return text


def normalize_yyyymmdd(value: Any) -> str:
    """接受 ``YYYYMMDD`` / ``YYYY-MM-DD`` / 更长事件戳；日历粒度只取前 8 位。"""
    text = "".join(ch for ch in str(value or "").strip() if ch.isdigit())
    return text[:8] if len(text) >= 8 else ""


def is_active_on(
    period: Dict[str, Any],
    trade_date: str,
    *,
    levels: Optional[Sequence[str]] = None,
) -> bool:
    d = normalize_yyyymmdd(trade_date)
    if not d:
        return False
    level = str(period.get("st_level") or "")
    if levels is not None and level not in levels:
        return False
    start = normalize_yyyymmdd(period.get("start_date"))
    if not start or d < start:
        return False
    end = normalize_yyyymmdd(period.get("end_date"))
    if end and d > end:
        return False
    return True


def period_overlaps_window(
    period: Dict[str, Any],
    window_start: str,
    window_end: str,
) -> bool:
    """时段 [start_date, end_date] 是否与闭区间窗相交；end 空表示仍有效。"""
    start = normalize_yyyymmdd(window_start)
    end = normalize_yyyymmdd(window_end)
    if not start or not end:
        return False
    row_start = normalize_yyyymmdd(period.get("start_date"))
    if not row_start or row_start > end:
        return False
    row_end = normalize_yyyymmdd(period.get("end_date"))
    if row_end and row_end < start:
        return False
    return True


def overlapping_window_sql(
    *,
    start_col: str = "start_date",
    end_col: str = "end_date",
    placeholder: str = "%s",
) -> str:
    """与 ``[window_start, window_end]`` 相交的 SQL 片段。

    绑定参数顺序为 ``(window_end, window_start)``：开始日不得晚于窗尾，
    结束日空/仍有效，或不得早于窗起。
    """
    return (
        f"{start_col} <= {placeholder} "
        f"AND ({end_col} IS NULL OR {end_col} = '' OR {end_col} >= {placeholder})"
    )


def records_to_st_periods(
    records: List[Dict[str, Any]],
    *,
    stock_id: str,
    source: str = "namechange",
    last_update: str = "",
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    sid = str(stock_id or "").strip()
    if not sid:
        return out

    for row in records:
        name = str(row.get("name") or "")
        level = classify_st_level(name)
        if not level:
            continue
        start = normalize_yyyymmdd(row.get("start_date"))
        if not start:
            continue
        end = normalize_yyyymmdd(row.get("end_date")) or None
        ann = normalize_yyyymmdd(row.get("ann_date")) or None
        reason = str(row.get("change_reason") or "").strip() or None
        out.append(
            {
                "stock_id": sid,
                "st_level": level,
                "start_date": start,
                "end_date": end,
                "name_snapshot": name[:64],
                "change_reason": reason,
                "ann_date": ann,
                "source": source,
                "last_update": last_update,
            }
        )
    return consolidate_st_periods(out)


def consolidate_st_periods(periods: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    去重主键、按 start_date 排序，并将未闭合的 end_date 截断到下一段 start 的前一日，
    避免 namechange 多行导致的时段重叠（尤其 end_date 为空时）。
    """
    if not periods:
        return []

    by_pk: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for row in periods:
        sid = str(row.get("stock_id") or "").strip()
        level = str(row.get("st_level") or "").strip()
        start = normalize_yyyymmdd(row.get("start_date"))
        if not sid or not level or not start:
            continue
        by_pk[(sid, level, start)] = dict(row)

    ordered = sorted(
        by_pk.values(),
        key=lambda p: (normalize_yyyymmdd(p.get("start_date")), str(p.get("st_level") or "")),
    )

    for i, period in enumerate(ordered):
        start = normalize_yyyymmdd(period.get("start_date"))
        end = normalize_yyyymmdd(period.get("end_date")) or None
        if i + 1 < len(ordered):
            next_start = normalize_yyyymmdd(ordered[i + 1].get("start_date"))
            if next_start and start and next_start > start:
                if not end or end >= next_start:
                    period["end_date"] = Utils.date.sub_days(next_start, 1)
        elif not end:
            period["end_date"] = None
        else:
            period["end_date"] = end

    return ordered


TIER_ST = "st"
TIER_STAR_ST = "star_st"
# 退市不是 namechange 戴帽档，但与 ST 标签共用口语 status tag 空间
TAG_DELISTED = "delisted"

_LEVEL_TO_TIER: Dict[str, str] = {
    ST_LEVEL_ST: TIER_ST,
    ST_LEVEL_SST: TIER_ST,
    ST_LEVEL_STAR_ST: TIER_STAR_ST,
    ST_LEVEL_S_STAR_ST: TIER_STAR_ST,
}


def active_status_tags(
    periods: Sequence[Dict[str, Any]],
    trade_date: str,
) -> List[str]:
    """某日生效的 ST 口语标签（``st`` / ``star_st``）；顺序固定，可同时存在。"""
    day = normalize_yyyymmdd(trade_date)
    if not day:
        return []
    found = set()
    for row in periods:
        if not is_active_on(row, day):
            continue
        tag = _LEVEL_TO_TIER.get(str(row.get("st_level") or "").strip())
        if tag:
            found.add(tag)
        level = str(row.get("st_level") or "").strip().lower()
        if level in (TIER_ST, TIER_STAR_ST):
            found.add(level)
    out: List[str] = []
    if TIER_ST in found:
        out.append(TIER_ST)
    if TIER_STAR_ST in found:
        out.append(TIER_STAR_ST)
    return out


def merge_status_tags_by_ids(
    stock_ids: Sequence[str],
    trade_date: str,
    *,
    periods_by_id: Mapping[str, Sequence[Mapping[str, Any]]],
    delist_date_by_id: Mapping[str, Any],
) -> Dict[str, List[str]]:
    """合并 ST 区间标签与退市日 → ``st`` / ``star_st`` / ``delisted``。

    ``delist_date_by_id`` 的值应为已清洗退市日（空 / None = 未退市）。
    """
    day = normalize_yyyymmdd(trade_date)
    ids: List[str] = []
    seen = set()
    for raw in stock_ids or ():
        sid = str(raw or "").strip()
        if not sid or sid in seen:
            continue
        seen.add(sid)
        ids.append(sid)
    out: Dict[str, List[str]] = {sid: [] for sid in ids}
    if not day or not ids:
        return out

    for sid in ids:
        tags = active_status_tags(list(periods_by_id.get(sid) or []), day)
        if tags:
            out[sid] = list(tags)

    for sid in ids:
        delist = normalize_yyyymmdd(delist_date_by_id.get(sid))
        if delist and day >= delist and TAG_DELISTED not in out[sid]:
            out[sid] = list(out[sid]) + [TAG_DELISTED]
    return out


def _merge_interval_bounds(
    intervals: List[Tuple[str, Optional[str]]],
) -> List[Tuple[str, Optional[str]]]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda x: x[0])
    merged: List[Tuple[str, Optional[str]]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if prev_end is None:
            continue
        if start <= Utils.date.add_days(prev_end, 1):
            if end is None:
                merged[-1] = (prev_start, None)
            else:
                merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def merge_periods_to_tiers(
    periods: Sequence[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    """
    将 DB 四档 ST 时段合并为口语两档：``st``（ST+SST）、``star_st``（*ST+S*ST）。
    返回每档合并后的区间列表（``st_level`` 字段为 tier 名，供 ``is_active_on`` 使用）。
    """
    buckets: Dict[str, List[Tuple[str, Optional[str]]]] = {
        TIER_ST: [],
        TIER_STAR_ST: [],
    }
    for row in periods:
        tier = _LEVEL_TO_TIER.get(str(row.get("st_level") or "").strip())
        if not tier:
            continue
        start = normalize_yyyymmdd(row.get("start_date"))
        if not start:
            continue
        end = normalize_yyyymmdd(row.get("end_date")) or None
        buckets[tier].append((start, end))

    out: Dict[str, List[Dict[str, Any]]] = {TIER_ST: [], TIER_STAR_ST: []}
    for tier, bounds in buckets.items():
        for start, end in _merge_interval_bounds(bounds):
            out[tier].append(
                {
                    "st_level": tier,
                    "start_date": start,
                    "end_date": end,
                }
            )
    return out


def is_tier_active_on(
    tier_periods: Sequence[Dict[str, Any]],
    trade_date: str,
    *,
    tier: str,
) -> bool:
    for period in tier_periods:
        if is_active_on(period, trade_date, levels=(tier,)):
            return True
    return False
