#!/usr/bin/env python3
"""由开市日 × session × bar_interval 生成 tick 时间戳。

- ``1d``：points = 开市日 ``YYYYMMDD``（与今日日历轴一致）
- ``8h`` 等粗粒度：每 segment 一根（首段用 start，其后用 end）→ A 股可对齐 lab ``0930/1500``
- ``1m`` / ``5m`` / ``Nm``：在各 segment 内按步长展开 ``YYYYMMDDHHMM``
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_HHMM = re.compile(r"^(\d{1,2}):(\d{2})$")
_INTERVAL = re.compile(r"^(\d+)(m|h|d)$", re.IGNORECASE)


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
        # 粗粒度：首段 start + 后续段 end（A 股 8h → 0930/1500）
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
]
