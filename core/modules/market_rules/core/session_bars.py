#!/usr/bin/env python3
"""由开市日 × session × bar_interval 生成 tick 时间戳。

- ``1d``：points = 开市日 ``YYYYMMDD``（与今日日历轴一致）
- 粗粒度 ``Nh``（段长 ≥ 半日量级）：每 segment 一根（首段用 start，其后用 end）
- ``1m`` / ``5m`` / ``Nm``：在各 segment 内按步长展开 ``YYYYMMDDHHMM``
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

_HHMM = re.compile(r"^(\d{1,2}):(\d{2})$")
_INTERVAL = re.compile(r"^(\d+)(m|h|d)$", re.IGNORECASE)

# 未挂载市场 / 无 session 时的 A 股常规收盘兜底（与 china_a_stock.json 对齐）
_FALLBACK_TZ = "Asia/Shanghai"
_FALLBACK_SESSION_END = "15:00"


def parse_session(raw: Any) -> Dict[str, Any]:
    """规范化 session 配置；无效则空 dict。"""
    if not isinstance(raw, dict):
        return {}
    segs_in = raw.get("segments")
    segments: List[Dict[str, str]] = []
    if isinstance(segs_in, list):
        for item in segs_in:
            if isinstance(item, dict):
                a = _norm_hhmm(item.get("start"))
                b = _norm_hhmm(item.get("end"))
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                a = _norm_hhmm(item[0])
                b = _norm_hhmm(item[1])
            else:
                continue
            if a and b and a < b:
                segments.append({"start": a, "end": b})
    tz = str(raw.get("timezone") or "").strip()
    desc = str(raw.get("description") or "").strip()
    out: Dict[str, Any] = {"segments": segments}
    if tz:
        out["timezone"] = tz
    if desc:
        out["description"] = desc
    return out


def is_regular_session_closed(
    session: Optional[Mapping[str, Any]] = None,
    *,
    now: Optional[datetime] = None,
) -> bool:
    """当前时刻是否已过常规连续竞价收盘（最后一段 ``end``）。

    用于「今日日 K 是否可视为已完成」：收盘后可将今天计为最新已完成交易日。
    ``session`` 空则按 A 股 ``Asia/Shanghai`` + ``15:00`` 兜底。
    """
    cfg = parse_session(session) if session is not None else {}
    tz_name = str(cfg.get("timezone") or "").strip() or _FALLBACK_TZ
    segments = cfg.get("segments") if isinstance(cfg.get("segments"), list) else []
    end_hhmm = ""
    for seg in segments:
        if isinstance(seg, dict):
            candidate = _norm_hhmm(seg.get("end"))
            if candidate and candidate > end_hhmm:
                end_hhmm = candidate
    if not end_hhmm:
        end_hhmm = _norm_hhmm(_FALLBACK_SESSION_END) or "1500"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo(_FALLBACK_TZ)
    current = now.astimezone(tz) if isinstance(now, datetime) else datetime.now(tz)
    # 周末：没有「今日」连续竞价，视为已收盘（调用方通常也不会把今日当交易日）
    if current.weekday() >= 5:
        return True
    end_minutes = _minutes(end_hhmm)
    now_minutes = current.hour * 60 + current.minute
    return now_minutes >= end_minutes


def _norm_hhmm(value: Any) -> str:
    text = str(value or "").strip()
    m = _HHMM.match(text)
    if not m:
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) == 4:
            return digits
        return ""
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return ""
    return f"{h:02d}{mi:02d}"


def _parse_interval(bar_interval: str) -> Tuple[str, int]:
    text = str(bar_interval or "1d").strip().lower()
    if text in ("1d", "d", "day", "daily"):
        return "d", 1
    m = _INTERVAL.match(text)
    if not m:
        raise ValueError(f"不支持的 bar_interval: {bar_interval!r}")
    n = int(m.group(1))
    unit = m.group(2).lower()
    if n <= 0:
        raise ValueError(f"bar_interval 步长须为正: {bar_interval!r}")
    return unit, n


def _minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[2:])


def _hhmm(total: int) -> str:
    h, m = divmod(total, 60)
    return f"{h:02d}{m:02d}"


def expand_session_bar_times(
    open_dates: Sequence[str],
    session: Optional[Mapping[str, Any]],
    bar_interval: str = "1d",
) -> List[str]:
    """生成有序 tick 列表。"""
    days = [str(d).strip() for d in open_dates if str(d).strip()]
    unit, step = _parse_interval(bar_interval)
    if unit == "d":
        return list(days)

    cfg = parse_session(session)
    raw_segs = list(cfg.get("segments") or [])
    segments: List[Tuple[str, str]] = []
    for item in raw_segs:
        if isinstance(item, dict):
            a, b = str(item.get("start") or ""), str(item.get("end") or "")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            a, b = str(item[0]), str(item[1])
        else:
            continue
        if a and b and a < b:
            segments.append((a, b))
    if not segments:
        raise ValueError("亚日 bar_interval 需要 session.segments（HH:MM 开收）")

    if unit == "h" and step >= 4:
        # 粗粒度 Nh：首段 start + 后续段 end（两段 session → 两根）
        stamps = [segments[0][0]] + [seg[1] for seg in segments[1:]]
        if len(segments) == 1:
            stamps = [segments[0][0], segments[0][1]]
        out: List[str] = []
        for day in days:
            d = day[:8] if len(day) >= 8 else day
            for hhmm in stamps:
                out.append(f"{d}{hhmm}")
        return out

    # 分钟 / 小时细粒度：半开区间 [start, end)
    step_min = step * 60 if unit == "h" else step
    out = []
    for day in days:
        d = day[:8] if len(day) >= 8 else day
        for start_hh, end_hh in segments:
            t = _minutes(start_hh)
            end_t = _minutes(end_hh)
            while t < end_t:
                out.append(f"{d}{_hhmm(t)}")
                t += step_min
    return out


__all__ = [
    "parse_session",
    "expand_session_bar_times",
    "is_regular_session_closed",
]
