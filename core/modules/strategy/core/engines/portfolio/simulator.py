"""Portfolio 账户事件回放。

本文件:
- PortfolioSimulator: 按 PortfolioEvent 序更新 Account、生成 Trade / equity_curve
- PortfolioSimResult / OpenLot: 回放结果与在途 lot
  边界: 负责资金层事件回放；不负责选仓（EnterSelection）或 enum 读盘。
    卖出流动性由枚举拆段，本层按 ``exit_ratio`` 兑现并取整到手，最后一笔清空零股。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

from core.modules.strategy.core.engines.portfolio.allocation_strategy import (
    AllocationStrategy,
    payoff_ratio,
)
from core.modules.strategy.core.engines.portfolio.data_class import (
    Account,
    PortfolioEvent,
    Position,
    Trade,
)
from core.modules.strategy.core.engines.portfolio.fee_calculator import FeeCalculator
from core.modules.strategy.core.engines.shared.services.hfq_roi import HfqRoi


@dataclass
class OpenLot:
    """已买入、待卖出的一笔投资。"""

    investment_id: str
    entity_id: str
    shares: int
    buy_price: float
    buy_date: str
    entry_price_hfq: float = 0.0
    initial_shares: int = 0
    fired_goal_names: Tuple[str, ...] = ()


def _lot_key(entity_id: str, investment_id: str) -> str:
    """开仓索引键：必须带 entity，否则跨股 investment_id 会串单。"""
    return f"{str(entity_id or '').strip()}\t{str(investment_id or '').strip()}"


@dataclass
class PortfolioSimResult:
    """回放结果。"""

    account: Account
    trades: List[Trade] = field(default_factory=list)
    equity_curve: List[Dict[str, float | int | str]] = field(default_factory=list)
    skipped_buys: int = 0
    skipped_sells: int = 0
    completed_count: int = 0
    win_count: int = 0
    buy_participation_skip: int = 0
    buy_participation_clipped: int = 0
    sell_participation_skip: int = 0
    sell_participation_clipped: int = 0
    # True：equity_curve 已换成开市日 hfq 盯市，可算夏普 / Sortino
    equity_marked_to_market: bool = False

    @property
    def success(self) -> bool:
        return True


@dataclass
class PortfolioSimulator:
    """按事件序回放买卖，更新账户。"""

    allocation: AllocationStrategy
    fee_calculator: FeeCalculator
    save_equity_curve: bool = True

    @classmethod
    def create(
        cls,
        *,
        allocation: AllocationStrategy,
        fee_calculator: FeeCalculator,
        save_equity_curve: bool = True,
    ) -> "PortfolioSimulator":
        return cls(
            allocation=allocation,
            fee_calculator=fee_calculator,
            save_equity_curve=save_equity_curve,
        )

    def run(
        self,
        events: Sequence[PortfolioEvent],
        *,
        initial_capital: float,
        on_progress: Optional[Callable[[int, int, str], None]] = None,
    ) -> PortfolioSimResult:
        account = Account(
            initial_cash=float(initial_capital),
            cash=float(initial_capital),
        )
        result = PortfolioSimResult(account=account)
        open_lots: Dict[str, OpenLot] = {}
        current_date = ""
        closed = (
            index_closed_rois(events) if self.allocation.mode == "kelly" else []
        )

        # 按事件序去重日期，作为时间轴进度 total（与选仓「按日」对齐）
        timeline_dates: List[str] = []
        seen_dates: Set[str] = set()
        for event in events:
            d = str(event.date or "").strip()
            if d and d not in seen_dates:
                seen_dates.add(d)
                timeline_dates.append(d)
        n_days = len(timeline_dates)
        day_done = 0

        for index, event in enumerate(events):
            date = str(event.date or "").strip()
            if self.save_equity_curve and current_date and date != current_date:
                self._append_equity(result, current_date)
            if date and date != current_date:
                current_date = date
                day_done += 1
                if on_progress is not None and n_days > 0:
                    on_progress(day_done, n_days, f"回放 {date}")
            elif date:
                current_date = date

            if event.is_buy():
                self._handle_buy(event, account, open_lots, result, closed)
            elif event.is_sell():
                self._handle_sell(
                    event,
                    account,
                    open_lots,
                    result,
                    is_last=_is_last_sell(events, index, event),
                )

        if self.save_equity_curve and current_date:
            self._append_equity(result, current_date)
        if on_progress is not None and n_days > 0 and day_done < n_days:
            on_progress(n_days, n_days, f"回放 {timeline_dates[-1]}")
        return result

    def _handle_buy(
        self,
        event: PortfolioEvent,
        account: Account,
        open_lots: Dict[str, OpenLot],
        result: PortfolioSimResult,
        closed: Sequence[Tuple[str, float]] = (),
    ) -> None:
        entity_id = str(event.entity_id or "").strip()
        inv_id = str(event.investment_id or "").strip()
        price = float(event.price or 0.0)
        if not entity_id or not inv_id or price <= 0:
            result.skipped_buys += 1
            return
        if account.has_position(entity_id):
            result.skipped_buys += 1
            return
        if account.open_position_count() >= self.allocation.max_portfolio_size:
            result.skipped_buys += 1
            return
        lot_key = _lot_key(entity_id, inv_id)
        if lot_key in open_lots:
            result.skipped_buys += 1
            return

        win_rate, payoff = self._kelly_sample(event.date, closed)
        shares = self.allocation.calculate_shares_to_buy(
            account,
            price,
            entity_id,
            win_rate=win_rate,
            payoff=payoff,
        )
        if shares <= 0:
            result.skipped_buys += 1
            return

        shares, part_tag = self.allocation.apply_participation(
            shares,
            bar_volume=event.bar_volume,
            entity_id=entity_id,
        )
        if part_tag in (
            self.allocation.liquidity.TAG_SKIP,
            self.allocation.liquidity.TAG_CLIP_ZERO,
        ):
            result.buy_participation_skip += 1
            result.skipped_buys += 1
            return
        if part_tag == self.allocation.liquidity.TAG_CLIPPED:
            result.buy_participation_clipped += 1
        if shares <= 0:
            result.skipped_buys += 1
            return

        fees = self.fee_calculator.calculate_fees(
            shares * price, "buy", as_of_date=str(event.date or "")
        )
        trade = Trade.make_buy(
            date=event.date,
            entity_id=entity_id,
            investment_id=inv_id,
            shares=shares,
            price=price,
            fees=fees,
            entry_price_hfq=float(getattr(event, "entry_price_hfq", 0.0) or 0.0),
        )
        total_cost = float(trade.total_cost or (trade.amount + trade.fees))
        if total_cost > account.cash:
            result.skipped_buys += 1
            return

        account.cash -= total_cost
        account.positions[entity_id] = Position(
            entity_id=entity_id,
            shares=shares,
            average_cost=total_cost / shares if shares > 0 else price,
            current_investment_id=inv_id,
        )
        open_lots[lot_key] = OpenLot(
            investment_id=inv_id,
            entity_id=entity_id,
            shares=shares,
            buy_price=price,
            buy_date=str(event.date or ""),
            entry_price_hfq=float(getattr(event, "entry_price_hfq", 0.0) or 0.0),
            initial_shares=shares,
        )
        trade.cash_after = account.cash
        trade.equity_after = account.equity({entity_id: price})
        result.trades.append(trade)

    def _handle_sell(
        self,
        event: PortfolioEvent,
        account: Account,
        open_lots: Dict[str, OpenLot],
        result: PortfolioSimResult,
        *,
        is_last: bool = True,
    ) -> None:
        inv_id = str(event.investment_id or "").strip()
        entity_id = str(event.entity_id or "").strip()
        lot_key = _lot_key(entity_id, inv_id)
        lot = open_lots.get(lot_key)
        if lot is None:
            result.skipped_sells += 1
            return
        entity_id = lot.entity_id
        position = account.get_position(entity_id)
        if position is None or position.shares <= 0:
            result.skipped_sells += 1
            open_lots.pop(lot_key, None)
            return

        buy_price = float(lot.buy_price or 0.0)
        if buy_price <= 0:
            result.skipped_sells += 1
            return
        remaining = int(position.shares)
        shares = self.allocation.size_sell_shares(
            remaining=remaining,
            initial_shares=int(lot.initial_shares or remaining),
            exit_ratio=getattr(event, "exit_ratio", 1.0),
            entity_id=entity_id,
            is_last=is_last,
        )
        if shares <= 0:
            result.skipped_sells += 1
            return

        roi = HfqRoi.to_finite(event.roi)
        proceeds = HfqRoi.mark_value(shares, buy_price, roi)
        fees = self.fee_calculator.calculate_fees(
            proceeds, "sell", as_of_date=str(event.date or "")
        )
        trade = Trade.make_sell(
            date=event.date,
            entity_id=entity_id,
            investment_id=inv_id,
            shares=shares,
            buy_price=buy_price,
            roi=roi,
            fees=fees,
        )
        net = float(trade.net_proceeds if trade.net_proceeds is not None else trade.amount - fees)
        account.cash += net
        position.realized_profit += float(trade.profit or 0.0)
        position.shares = max(0, remaining - shares)
        if position.shares <= 0:
            position.current_investment_id = None
            open_lots.pop(lot_key, None)
            result.completed_count += 1
            if float(trade.profit or 0.0) > 0:
                result.win_count += 1
        else:
            lot.shares = int(position.shares)

        trade.cash_after = account.cash
        trade.equity_after = account.equity({entity_id: float(trade.price or 0.0)})
        result.trades.append(trade)

    def _kelly_sample(
        self,
        buy_date: str,
        closed: Sequence[Tuple[str, float]],
    ) -> Tuple[Optional[float], Optional[float]]:
        """买入日之前已平仓机会的胜率和盈亏比。没有样本时返回空，改走默认仓位。"""
        if self.allocation.mode != "kelly":
            return None, None
        day = str(buy_date or "").strip()
        rois = [roi for exit_day, roi in closed if exit_day and exit_day < day]
        if not rois:
            return None, None
        win_rate, payoff = payoff_ratio(rois)
        return win_rate, payoff

    def _append_equity(self, result: PortfolioSimResult, date: str) -> None:
        account = result.account
        result.equity_curve.append(
            {
                "date": date,
                "cash": float(account.cash),
                "equity": float(account.equity({})),
                "open_positions": int(account.open_position_count()),
            }
        )


def index_closed_rois(events: Sequence[PortfolioEvent]) -> List[Tuple[str, float]]:
    """每笔已完全平仓的机会 → (最后卖出日, 按卖出比例加权的 ROI)。"""
    grouped: Dict[str, List[PortfolioEvent]] = {}
    for event in events:
        if not event.is_sell():
            continue
        key = _lot_key(event.entity_id, event.investment_id)
        if not key.strip("\t"):
            continue
        grouped.setdefault(key, []).append(event)
    closed: List[Tuple[str, float]] = []
    for sells in grouped.values():
        ratio = 0.0
        weighted = 0.0
        exit_day = ""
        for sell in sells:
            part = float(sell.exit_ratio or 0.0)
            if part <= 0:
                part = 1.0
            ratio += part
            weighted += part * float(sell.roi or 0.0)
            day = str(sell.date or "").strip()
            if day > exit_day:
                exit_day = day
        if not exit_day or ratio < 1.0 - 1e-9:
            continue
        closed.append((exit_day, weighted))
    closed.sort()
    return closed


def _is_last_sell(
    events: Sequence[PortfolioEvent],
    index: int,
    event: PortfolioEvent,
) -> bool:
    key = _lot_key(event.entity_id, event.investment_id)
    for later in events[index + 1 :]:
        if later.is_sell() and _lot_key(later.entity_id, later.investment_id) == key:
            return False
    return True


__all__ = ["OpenLot", "PortfolioSimResult", "PortfolioSimulator"]
