"""期末未平仓：盯市快照与报告块。不写退出日，不进胜率。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from core.modules.strategy.core.engines.shared.services.hfq_roi.hfq_roi import HfqRoi
from core.modules.strategy.core.engines.shared.services.safe_values.safe_bar_value import (
    PriceLayer,
    SafeBarValue,
)
from core.modules.strategy.core.helpers.trade_date import trade_date_of

BOUNDARY_EXIT_REASONS = frozenset(
    {"simulate_end", "enumeration_end", "backtest_end"}
)
_OPEN_LIFECYCLES = frozenset(
    {"open", "holding", "active", "pending_to_enter", "pending_to_exit"}
)


def is_closed_trade(row: Any) -> bool:
    """有退出日，且原因不是样本边界。``max_holding`` 算已平仓。"""
    reason = str(getattr(row, "exit_reason", "") or "").strip().lower()
    if reason in BOUNDARY_EXIT_REASONS:
        return False
    if not str(getattr(row, "exit_date", "") or "").strip():
        return False
    lifecycle = getattr(row, "lifecycle", "")
    if hasattr(lifecycle, "value"):
        lifecycle = lifecycle.value
    if str(lifecycle or "").strip().lower() in _OPEN_LIFECYCLES:
        return False
    return True


def try_calendar_span(start: str, end: str) -> Optional[int]:
    """自然日跨度。日期解析不了则返回 None，同一天为 0。亚日戳先落到交易日。"""
    a = trade_date_of(start)
    b = trade_date_of(end)
    if not a or not b:
        return None
    try:
        d0 = datetime.strptime(a, "%Y%m%d")
        d1 = datetime.strptime(b, "%Y%m%d")
    except ValueError:
        return None
    return max(0, (d1 - d0).days)


def calendar_span(start: str, end: str) -> int:
    spanned = try_calendar_span(start, end)
    return 0 if spanned is None else spanned


def _median(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


@dataclass
class OpenHead:
    """期末未平仓短表的一行。没有盯市收益率时 ``mark_roi`` 为 None。"""

    entity_id: str = ""
    days: int = 0
    mark_roi: Optional[float] = None
    mark_pnl: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "days": int(self.days),
            "mark_roi": self.mark_roi,
            "mark_pnl": self.mark_pnl,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "OpenHead":
        data = raw if isinstance(raw, dict) else {}
        roi = data.get("mark_roi")
        pnl = data.get("mark_pnl")
        return cls(
            entity_id=str(data.get("entity_id") or "").strip(),
            days=int(data.get("days") or 0),
            mark_roi=None if roi is None or roi == "" else float(roi),
            mark_pnl=None if pnl is None or pnl == "" else float(pnl),
        )


@dataclass
class OpenBook:
    """三份报告共用的期末未平仓块。"""

    open_count: int = 0
    entry_count: int = 0
    open_ratio: float = 0.0
    median_days: float = 0.0
    max_days: int = 0
    mark_up_count: int = 0
    mark_down_count: int = 0
    median_mark_roi: float = 0.0
    unrealized_pnl: float = 0.0
    unrealized_equity_share: float = 0.0
    heads: List[OpenHead] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "open_count": int(self.open_count),
            "entry_count": int(self.entry_count),
            "open_ratio": float(self.open_ratio),
            "median_days": float(self.median_days),
            "max_days": int(self.max_days),
            "mark_up_count": int(self.mark_up_count),
            "mark_down_count": int(self.mark_down_count),
            "median_mark_roi": float(self.median_mark_roi),
            "unrealized_pnl": float(self.unrealized_pnl),
            "unrealized_equity_share": float(self.unrealized_equity_share),
            "heads": [head.to_dict() for head in self.heads],
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "OpenBook":
        data = raw if isinstance(raw, dict) else {}
        return cls(
            open_count=int(data.get("open_count") or 0),
            entry_count=int(data.get("entry_count") or 0),
            open_ratio=float(data.get("open_ratio") or 0.0),
            median_days=float(data.get("median_days") or 0.0),
            max_days=int(data.get("max_days") or 0),
            mark_up_count=int(data.get("mark_up_count") or 0),
            mark_down_count=int(data.get("mark_down_count") or 0),
            median_mark_roi=float(data.get("median_mark_roi") or 0.0),
            unrealized_pnl=float(data.get("unrealized_pnl") or 0.0),
            unrealized_equity_share=float(data.get("unrealized_equity_share") or 0.0),
            heads=[
                OpenHead.from_dict(item)
                for item in (data.get("heads") or [])
                if isinstance(item, dict)
            ],
        )

    def to_ui_dict(self) -> Dict[str, Any]:
        return {
            "openCount": int(self.open_count),
            "entryCount": int(self.entry_count),
            "openRatioPct": round(self.open_ratio * 100.0, 1),
            "medianDays": round(self.median_days, 1),
            "maxDays": int(self.max_days),
            "markUpCount": int(self.mark_up_count),
            "markDownCount": int(self.mark_down_count),
            "medianMarkRoiPct": round(self.median_mark_roi * 100.0, 2),
            "unrealizedPnl": round(self.unrealized_pnl, 2),
            "unrealizedEquityPct": round(self.unrealized_equity_share * 100.0, 2),
            "heads": [
                {
                    "entityId": head.entity_id,
                    "days": int(head.days),
                    "markRoiPct": (
                        None
                        if head.mark_roi is None
                        else round(float(head.mark_roi) * 100.0, 2)
                    ),
                    "markPnl": head.mark_pnl,
                }
                for head in self.heads
            ],
        }


def present_line(
    book: OpenBook,
    *,
    with_mark_roi: bool = False,
    with_money: bool = False,
) -> str:
    """成绩后面单独一句。没有未平仓时只报笔数。"""
    if int(book.open_count or 0) <= 0:
        return "期末未平仓 0 笔。未计入胜率"
    text = (
        f"期末未平仓 {book.open_count}/{book.entry_count}"
        f"（{book.open_ratio * 100:.1f}%），"
        f"已持有中位 {book.median_days:.0f} 天、最长 {book.max_days} 天"
    )
    if with_mark_roi:
        text += (
            f"，盯市中位 {book.median_mark_roi * 100:.2f}%"
            f"（涨 {book.mark_up_count} / 跌 {book.mark_down_count}，未成交）"
        )
    if with_money:
        text += (
            f"，未实现 {book.unrealized_pnl:.2f}"
            f"（占最终资产 {book.unrealized_equity_share * 100:.2f}%）"
        )
    return text + "。未计入胜率"


def summarize(
    *,
    entry_count: int,
    days: Sequence[int],
    mark_rois: Optional[Sequence[float]] = None,
    unrealized_pnl: float = 0.0,
    final_equity: float = 0.0,
    heads: Optional[Sequence[OpenHead]] = None,
) -> OpenBook:
    held = [int(d) for d in days]
    rois = [float(r) for r in (mark_rois or [])]
    open_count = len(held)
    entered = max(0, int(entry_count))
    up = sum(1 for roi in rois if roi > 0)
    down = sum(1 for roi in rois if roi < 0)
    share = (
        float(unrealized_pnl) / float(final_equity)
        if final_equity
        else 0.0
    )
    ordered = list(heads or [])
    return OpenBook(
        open_count=open_count,
        entry_count=entered,
        open_ratio=(float(open_count) / float(entered)) if entered else 0.0,
        median_days=round(_median([float(d) for d in held]), 1),
        max_days=max(held) if held else 0,
        mark_up_count=up,
        mark_down_count=down,
        median_mark_roi=round(_median(rois), 6) if rois else 0.0,
        unrealized_pnl=round(float(unrealized_pnl), 2),
        unrealized_equity_share=round(share, 6),
        heads=ordered[:8],
    )


def stamp_open_position(investment: Any) -> Dict[str, float | str]:
    """从最后一根 K 线写盯市。没有收盘价则字段留空，不写成卖出。"""
    empty: Dict[str, float | str] = {
        "mark_date": "",
        "mark_price": 0.0,
        "mark_price_hfq": 0.0,
        "mark_roi": 0.0,
        "remaining_ratio": 0.0,
    }
    entry = getattr(investment, "entry", None)
    entry_date = str(getattr(entry, "date", "") or "").strip()
    if not entry_date:
        return empty
    runtime = getattr(investment, "runtime_state", None)
    bar = getattr(runtime, "last_bar", None) if runtime is not None else None
    if not isinstance(bar, dict) or not bar:
        return empty
    close_qfq = SafeBarValue.optional_float(bar, "close")
    close_hfq = SafeBarValue.optional_float(bar, "close", layer=PriceLayer.HFQ)
    if close_qfq is None and close_hfq is None:
        return empty
    raw_day = str(bar.get("date") or bar.get("bar_time") or "").strip()
    mark_date = trade_date_of(raw_day) or raw_day[:8]
    entry_hfq = float(getattr(entry, "price_hfq", 0.0) or 0.0)
    mark_roi = HfqRoi.ratio(entry_hfq, close_hfq or 0.0) if close_hfq else 0.0
    remaining = float(getattr(runtime, "remaining_ratio", 1.0) or 0.0)
    return {
        "mark_date": mark_date,
        "mark_price": float(close_qfq or 0.0),
        "mark_price_hfq": float(close_hfq or 0.0),
        "mark_roi": float(mark_roi),
        "remaining_ratio": remaining,
    }


@dataclass
class LotShares:
    """一笔机会上的剩余股数。卖光后 ``shares`` 为 0，``last_sell`` 仍保留。"""

    entity_id: str
    investment_id: str
    shares: int = 0
    first_buy: str = ""
    last_sell: str = ""


def accumulate_lot_shares(trades: Sequence[Any]) -> List[LotShares]:
    """按股票 + 机会号累计剩余股数。卖出用成交股数扣，不按手数加减一。"""
    from core.modules.strategy.core.engines.portfolio.data_class import lot_key

    ordered: Dict[str, LotShares] = {}
    for trade in trades or ():
        entity = str(getattr(trade, "entity_id", "") or "").strip()
        inv = str(getattr(trade, "investment_id", "") or "").strip()
        if not entity:
            continue
        shares = int(getattr(trade, "shares", 0) or 0)
        key = lot_key(entity, inv)
        day = str(getattr(trade, "date", "") or "")
        is_buy = bool(getattr(trade, "is_buy", lambda: False)())
        is_sell = bool(getattr(trade, "is_sell", lambda: False)())
        if is_buy:
            slot = ordered.get(key)
            if slot is None:
                slot = LotShares(
                    entity_id=entity,
                    investment_id=inv,
                    first_buy=day,
                )
                ordered[key] = slot
            elif not slot.first_buy:
                slot.first_buy = day
            slot.shares += shares
        elif is_sell and key in ordered:
            slot = ordered[key]
            slot.shares = max(0, int(slot.shares) - shares)
            if day:
                slot.last_sell = day
    return list(ordered.values())


def _walk_open_lots(trades: Sequence[Any]) -> List[LotShares]:
    """仍有剩余股数、并且有买入日的机会。"""
    return [
        slot
        for slot in accumulate_lot_shares(trades)
        if int(slot.shares) > 0 and str(slot.first_buy)
    ]


def portfolio_open_days(trades: Sequence[Any], end_date: str) -> List[int]:
    """仍有剩余股数的买入，持有到曲线末日的自然日。"""
    return [
        calendar_span(str(slot.first_buy), end_date)
        for slot in _walk_open_lots(trades)
    ]


def portfolio_open_heads(trades: Sequence[Any], end_date: str) -> List[OpenHead]:
    heads = [
        OpenHead(
            entity_id=str(slot.entity_id),
            days=calendar_span(str(slot.first_buy), end_date),
        )
        for slot in _walk_open_lots(trades)
    ]
    heads.sort(key=lambda item: (-item.days, item.entity_id))
    return heads


__all__ = [
    "BOUNDARY_EXIT_REASONS",
    "OpenBook",
    "OpenHead",
    "LotShares",
    "accumulate_lot_shares",
    "calendar_span",
    "try_calendar_span",
    "is_closed_trade",
    "portfolio_open_days",
    "portfolio_open_heads",
    "present_line",
    "stamp_open_position",
    "summarize",
]
