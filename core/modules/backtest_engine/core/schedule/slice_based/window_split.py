"""按开市日切 timeline 窗（clock 轴上一点 ≠ 一天）。"""

from __future__ import annotations

from typing import List, Sequence, Tuple


def trade_date_key(point: str, *, index: int = 0) -> str:
    """交易日键：可解析则 ``YYYYMMDD``，否则退化为 point 自身（日线单测桩）。"""
    raw = str(point or "").strip()
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) >= 8:
        return digits[:8]
    return raw or f"_{index}"


def group_indices_by_trade_date(
    points: Sequence[str],
) -> List[Tuple[int, int]]:
    """连续同交易日的 inclusive ``(start_idx, end_idx)``。"""
    if not points:
        return []
    groups: List[Tuple[int, int]] = []
    start = 0
    prev = trade_date_key(points[0], index=0)
    for i in range(1, len(points)):
        key = trade_date_key(points[i], index=i)
        if key != prev:
            groups.append((start, i - 1))
            start = i
            prev = key
    groups.append((start, len(points) - 1))
    return groups


def split_windows_by_open_days(
    points: Sequence[str],
    slice_open_days: int,
) -> List[Tuple[int, int]]:
    """按 ``slice_open_days`` 个开市日切 inclusive 点下标窗。

    日线（1 point/日）与旧 ``range(0, n, days)`` 等价；亚日多 tick/日仍按日计宽。
    """
    day_groups = group_indices_by_trade_date(points)
    if not day_groups:
        return []
    width = max(1, int(slice_open_days))
    windows: List[Tuple[int, int]] = []
    for i in range(0, len(day_groups), width):
        chunk = day_groups[i : i + width]
        windows.append((chunk[0][0], chunk[-1][1]))
    return windows


def end_index_for_open_days(
    points: Sequence[str],
    start_idx: int,
    open_days: int,
) -> int:
    """从 ``start_idx`` 起覆盖 ``open_days`` 个开市日的末点下标（夹在合法范围内）。"""
    n = len(points)
    if n <= 0 or start_idx < 0 or start_idx >= n:
        return max(-1, n - 1)
    width = max(1, int(open_days))
    day_groups = group_indices_by_trade_date(points)
    # 找到包含 start_idx 的交易日组
    group_i = 0
    for i, (a, b) in enumerate(day_groups):
        if a <= start_idx <= b:
            group_i = i
            break
        if a > start_idx:
            group_i = i
            break
    end_group = min(group_i + width - 1, len(day_groups) - 1)
    return day_groups[end_group][1]


__all__ = [
    "trade_date_key",
    "group_indices_by_trade_date",
    "split_windows_by_open_days",
    "end_index_for_open_days",
]
