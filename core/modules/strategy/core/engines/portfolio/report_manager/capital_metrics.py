"""Portfolio 衍生指标（曲线 / 回撤 / 利用率 / 集中度 / 夏普 Sortino）。

边界: 纯计算；无 IO。调用方: OverallReport / EntityListReport build。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

_VOL_EPS = 1e-12


def trading_days_per_year() -> float:
    """年化用交易日数：问已 mount 的 MarketRules（无静默默认）。"""
    from core.modules.market_rules import MarketRules

    return float(MarketRules.current().trading_days_per_year())


def daily_returns(equity_values: Sequence[float]) -> List[float]:
    """相邻净值的简单收益率；前一日净值须 > 0。"""
    out: List[float] = []
    vals = [float(v) for v in equity_values]
    for prev, cur in zip(vals, vals[1:], strict=False):
        if not math.isfinite(prev) or not math.isfinite(cur) or prev <= _VOL_EPS:
            continue
        out.append((cur - prev) / prev)
    return out


def annualized_risk_ratios(
    equity_values: Sequence[float],
    *,
    rf_daily: float | Sequence[float] = 0.0,
    mar: float | Sequence[float] | None = None,
    periods_per_year: float | None = None,
) -> Tuple[Optional[float], Optional[float]]:
    """日频净值 → 年化夏普 / Sortino。

    ``rf_daily``：每个收益段的无风险日利率（标量或与段数等长的序列）。
    默认 ``MAR = rf``（Sortino 与夏普同一条现金成本）。段数不足 2 或波动≈0 时返回 ``None``。
    Sortino 分母用全部交易日的 ``min(r − MAR, 0)²`` 均值（上涨日贡献 0）。
    ``periods_per_year`` 默认问 MarketRules.trading_days_per_year()。
    """
    vals = [float(v) for v in equity_values]
    n_steps = max(0, len(vals) - 1)
    rf_steps = _as_daily_series(rf_daily, n_steps)
    mar_steps = rf_steps if mar is None else _as_daily_series(mar, n_steps)
    excess: List[float] = []
    vs_mar: List[float] = []
    for i, (prev, cur) in enumerate(zip(vals, vals[1:], strict=False)):
        if not math.isfinite(prev) or not math.isfinite(cur) or prev <= _VOL_EPS:
            continue
        ret = (cur - prev) / prev
        rf_i = rf_steps[i] if i < len(rf_steps) else 0.0
        mar_i = mar_steps[i] if i < len(mar_steps) else 0.0
        excess.append(ret - rf_i)
        vs_mar.append(ret - mar_i)
    if len(excess) < 2:
        return None, None
    mean_excess = sum(excess) / float(len(excess))
    mean_vs_mar = sum(vs_mar) / float(len(vs_mar))
    std = _sample_std(excess)
    down = _downside_deviation(vs_mar)
    ppy = (
        float(periods_per_year)
        if periods_per_year is not None
        else trading_days_per_year()
    )
    scale = math.sqrt(float(ppy))
    sharpe = (mean_excess / std * scale) if std is not None else None
    sortino = (mean_vs_mar / down * scale) if down is not None else None
    return sharpe, sortino


def _as_daily_series(value: float | Sequence[float] | None, n: int) -> List[float]:
    if n <= 0:
        return []
    if value is None or isinstance(value, (int, float)):
        return [float(value or 0.0)] * n
    seq = [float(x or 0.0) for x in list(value)]
    if len(seq) == n:
        return seq
    if len(seq) == n + 1:
        return seq[1:]
    if not seq:
        return [0.0] * n
    if len(seq) < n:
        return seq + [seq[-1]] * (n - len(seq))
    return seq[:n]


def _sample_std(values: Sequence[float]) -> Optional[float]:
    n = len(values)
    if n < 2:
        return None
    mean = sum(values) / float(n)
    var = sum((x - mean) ** 2 for x in values) / float(n - 1)
    if not math.isfinite(var) or var <= _VOL_EPS:
        return None
    return math.sqrt(var)


def _underwater_days(values: Sequence[float], start_peak: float) -> int:
    """从跌破前高到重新回到前高之间的天数。未收回的一段也算。"""
    peak = float(start_peak or 0.0)
    longest = 0
    run = 0
    for value in values:
        equity = float(value)
        if equity > peak + 1e-9:
            peak = equity
            run = 0
            continue
        if equity < peak - 1e-9:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return int(longest)


def _downside_deviation(vs_mar: Sequence[float]) -> Optional[float]:
    n = len(vs_mar)
    if n < 1:
        return None
    sq_mean = sum(min(x, 0.0) ** 2 for x in vs_mar) / float(n)
    if not math.isfinite(sq_mean) or sq_mean <= _VOL_EPS:
        return None
    return math.sqrt(sq_mean)


@dataclass
class EquityCurves:
    """权益 / 回撤曲线（可降采样）。"""

    equity_curve_labels: List[str] = field(default_factory=list)
    equity_curve_values: List[float] = field(default_factory=list)
    drawdown_curve_values: List[float] = field(default_factory=list)
    max_drawdown: float = 0.0
    max_drawdown_duration_days: int = 0
    average_open_positions: float = 0.0
    peak_open_positions: int = 0
    full_exposure_days_ratio_pct: float = 0.0
    average_cash_ratio_pct: float = 0.0
    # 平均资金利用率 = 100 − 平均现金占比（按日）
    capital_utilization_ratio_pct: float = 0.0
    # 最高资金利用率 = max(100 − 当日现金占比)
    peak_capital_utilization_ratio_pct: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "equity_curve_labels": list(self.equity_curve_labels),
            "equity_curve_values": list(self.equity_curve_values),
            "drawdown_curve_values": list(self.drawdown_curve_values),
            "max_drawdown": self.max_drawdown,
            "max_drawdown_duration_days": self.max_drawdown_duration_days,
            "average_open_positions": self.average_open_positions,
            "peak_open_positions": self.peak_open_positions,
            "full_exposure_days_ratio_pct": self.full_exposure_days_ratio_pct,
            "average_cash_ratio_pct": self.average_cash_ratio_pct,
            "capital_utilization_ratio_pct": self.capital_utilization_ratio_pct,
            "peak_capital_utilization_ratio_pct": (
                self.peak_capital_utilization_ratio_pct
            ),
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "EquityCurves":
        data = raw or {}
        return cls(
            equity_curve_labels=[str(x) for x in (data.get("equity_curve_labels") or [])],
            equity_curve_values=[
                float(v or 0.0) for v in (data.get("equity_curve_values") or [])
            ],
            drawdown_curve_values=[
                float(v or 0.0) for v in (data.get("drawdown_curve_values") or [])
            ],
            max_drawdown=float(data.get("max_drawdown") or 0.0),
            max_drawdown_duration_days=int(data.get("max_drawdown_duration_days") or 0),
            average_open_positions=float(data.get("average_open_positions") or 0.0),
            peak_open_positions=int(data.get("peak_open_positions") or 0),
            full_exposure_days_ratio_pct=float(
                data.get("full_exposure_days_ratio_pct") or 0.0
            ),
            average_cash_ratio_pct=float(data.get("average_cash_ratio_pct") or 0.0),
            capital_utilization_ratio_pct=float(
                data.get("capital_utilization_ratio_pct") or 0.0
            ),
            peak_capital_utilization_ratio_pct=float(
                data.get("peak_capital_utilization_ratio_pct") or 0.0
            ),
        )

    @classmethod
    def downsample_indices(cls, n: int, max_points: int = 80) -> List[int]:
        if n <= 0:
            return []
        if n <= max_points:
            return list(range(n))
        out: List[int] = []
        for k in range(max_points):
            idx = int(round(k * (n - 1) / max(1, max_points - 1)))
            out.append(min(idx, n - 1))
        return sorted(set(out))

    @classmethod
    def point_equity(cls, point: Dict[str, Any]) -> float:
        return float(
            point.get("equity")
            if point.get("equity") is not None
            else point.get("total_equity")
            or 0.0
        )

    @classmethod
    def point_cash(cls, point: Dict[str, Any]) -> float:
        return float(
            point.get("cash")
            if point.get("cash") is not None
            else point.get("cash_balance")
            or 0.0
        )

    @classmethod
    def compute(
        cls,
        equity_curve: Sequence[Dict[str, Any]],
        *,
        initial_capital: float,
    ) -> "EquityCurves":
        points = list(equity_curve or [])
        ic = float(initial_capital or 0.0)
        if not points and ic >= 0:
            points = [
                {"date": "期初", "cash": ic, "equity": ic, "open_positions": 0},
                {"date": "期末", "cash": ic, "equity": ic, "open_positions": 0},
            ]

        labels_full: List[str] = []
        vals_full: List[float] = []
        opens_full: List[float] = []
        cash_ratio_full: List[float] = []
        peak = ic
        max_dd = 0.0
        for p in points:
            labels_full.append(str(p.get("date") or "")[:16])
            eq = cls.point_equity(p)
            vals_full.append(eq)
            opens_full.append(float(p.get("open_positions") or 0))
            te = eq if eq > 1e-9 else 1.0
            cash_ratio_full.append(cls.point_cash(p) / te * 100.0)
            peak = max(peak, eq)
            dd = ((peak - eq) / peak) if peak > 1e-9 else 0.0
            max_dd = max(max_dd, dd)

        peak_run = ic
        drawdown_full: List[float] = []
        for v in vals_full:
            peak_run = max(peak_run, v)
            dd_pct = ((peak_run - v) / peak_run * 100.0) if peak_run > 1e-9 else 0.0
            drawdown_full.append(round(dd_pct, 4))

        idxs = cls.downsample_indices(len(vals_full), 80)
        peak_open = max(opens_full) if opens_full else 0.0
        avg_open = sum(opens_full) / len(opens_full) if opens_full else 0.0
        n_days = len(opens_full)
        full_exp_days = (
            sum(1 for o in opens_full if peak_open > 0 and o >= peak_open - 0.5)
            if peak_open > 0
            else 0
        )
        avg_cash = sum(cash_ratio_full) / len(cash_ratio_full) if cash_ratio_full else 0.0
        util_full = [
            max(0.0, min(100.0, 100.0 - ratio)) for ratio in cash_ratio_full
        ]
        avg_util = sum(util_full) / len(util_full) if util_full else 0.0
        peak_util = max(util_full) if util_full else 0.0

        max_dd_duration = _underwater_days(vals_full, ic)

        return cls(
            equity_curve_labels=[labels_full[i] for i in idxs],
            equity_curve_values=[vals_full[i] for i in idxs],
            drawdown_curve_values=[drawdown_full[i] for i in idxs],
            max_drawdown=round(max_dd, 6),
            max_drawdown_duration_days=int(max_dd_duration),
            average_open_positions=round(avg_open, 3),
            peak_open_positions=int(round(peak_open)),
            full_exposure_days_ratio_pct=round(
                (full_exp_days / n_days * 100.0) if n_days else 0.0, 2
            ),
            average_cash_ratio_pct=round(avg_cash, 2),
            capital_utilization_ratio_pct=round(avg_util, 2),
            peak_capital_utilization_ratio_pct=round(peak_util, 2),
        )


@dataclass
class TradeQualityMetrics:
    """成交质量 / 风险尾部。

    ``worst_sell_pnls``：单笔卖出盈亏从低到高的前三笔，可能含盈利。
    """

    win_trades: int = 0
    loss_trades: int = 0
    total_profit: float = 0.0
    avg_pnl_per_trade: float = 0.0
    max_consecutive_losing_sells: int = 0
    worst_sell_pnls: List[float] = field(default_factory=list)
    stock_count: int = 0
    average_trades_per_stock: float = 0.0
    top5_profit_concentration_pct: float = 0.0
    stock_profit_coefficient_of_variation: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "win_trades": self.win_trades,
            "loss_trades": self.loss_trades,
            "total_profit": self.total_profit,
            "avg_pnl_per_trade": self.avg_pnl_per_trade,
            "max_consecutive_losing_sells": self.max_consecutive_losing_sells,
            "worst_sell_pnls": list(self.worst_sell_pnls),
            "stock_count": self.stock_count,
            "average_trades_per_stock": self.average_trades_per_stock,
            "top5_profit_concentration_pct": self.top5_profit_concentration_pct,
            "stock_profit_coefficient_of_variation": (
                self.stock_profit_coefficient_of_variation
            ),
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "TradeQualityMetrics":
        data = raw or {}
        return cls(
            win_trades=int(data.get("win_trades") or 0),
            loss_trades=int(data.get("loss_trades") or 0),
            total_profit=float(data.get("total_profit") or 0.0),
            avg_pnl_per_trade=float(data.get("avg_pnl_per_trade") or 0.0),
            max_consecutive_losing_sells=int(
                data.get("max_consecutive_losing_sells") or 0
            ),
            worst_sell_pnls=[
                float(v or 0.0) for v in (data.get("worst_sell_pnls") or [])
            ],
            stock_count=int(data.get("stock_count") or 0),
            average_trades_per_stock=float(data.get("average_trades_per_stock") or 0.0),
            top5_profit_concentration_pct=float(
                data.get("top5_profit_concentration_pct") or 0.0
            ),
            stock_profit_coefficient_of_variation=float(
                data.get("stock_profit_coefficient_of_variation") or 0.0
            ),
        )

    @classmethod
    def _profit_cv(cls, values: Sequence[float]) -> float:
        vals = [float(v) for v in values]
        if len(vals) < 2:
            return 0.0
        mean = sum(vals) / len(vals)
        if abs(mean) < 1e-12:
            return 0.0
        var = sum((x - mean) ** 2 for x in vals) / (len(vals) - 1)
        return (var**0.5) / abs(mean)

    @classmethod
    def compute(
        cls,
        trades: Sequence[Any],
        *,
        per_entity_profit: Dict[str, float],
        per_entity_sells: Dict[str, int],
    ) -> "TradeQualityMetrics":
        sells = [t for t in trades if getattr(t, "is_sell", lambda: False)()]
        pnls = [float(getattr(t, "profit", 0.0) or 0.0) for t in sells]
        wins = sum(1 for p in pnls if p > 0)
        losses = sum(1 for p in pnls if p <= 0)
        total_profit = sum(pnls)
        avg = (total_profit / float(len(pnls))) if pnls else 0.0

        worst = sorted(pnls)[:3]
        while len(worst) < 3:
            worst.append(0.0)

        streak = 0
        max_streak = 0
        for t in sorted(sells, key=lambda x: str(getattr(x, "date", "") or "")):
            pnl = float(getattr(t, "profit", 0.0) or 0.0)
            if pnl < 0:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0

        profits = list(per_entity_profit.values())
        positive = [x for x in profits if x > 0]
        positive_sum = sum(positive)
        top5 = sum(sorted(positive, reverse=True)[:5])
        stock_cnt = len(per_entity_profit)
        sell_n = sum(per_entity_sells.values())
        return cls(
            win_trades=wins,
            loss_trades=losses,
            total_profit=round(total_profit, 2),
            avg_pnl_per_trade=round(avg, 2),
            max_consecutive_losing_sells=int(max_streak),
            worst_sell_pnls=[round(x, 2) for x in worst[:3]],
            stock_count=stock_cnt,
            average_trades_per_stock=round(
                (float(sell_n) / float(stock_cnt)) if stock_cnt else 0.0, 4
            ),
            top5_profit_concentration_pct=round(
                (top5 / positive_sum * 100.0) if positive_sum > 1e-9 else 0.0, 2
            ),
            stock_profit_coefficient_of_variation=round(cls._profit_cv(profits), 4),
        )


@dataclass
class SkipMetrics:
    """执行跳过（对齐 UI executionSkips）。"""

    skipped_buy_at_limit_up: int = 0
    skipped_sell_at_limit_down: int = 0
    skipped_stock_status: int = 0
    skipped_buy_participation: int = 0
    skipped_sell_participation: int = 0
    clipped_buy_participation: int = 0
    clipped_sell_participation: int = 0
    skipped_sell_below_min_lot: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skipped_buy_at_limit_up": self.skipped_buy_at_limit_up,
            "skipped_sell_at_limit_down": self.skipped_sell_at_limit_down,
            "skipped_stock_status": self.skipped_stock_status,
            "skipped_buy_participation": self.skipped_buy_participation,
            "skipped_sell_participation": self.skipped_sell_participation,
            "clipped_buy_participation": self.clipped_buy_participation,
            "clipped_sell_participation": self.clipped_sell_participation,
            "skipped_sell_below_min_lot": self.skipped_sell_below_min_lot,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "SkipMetrics":
        data = raw or {}
        return cls(
            skipped_buy_at_limit_up=int(data.get("skipped_buy_at_limit_up") or 0),
            skipped_sell_at_limit_down=int(data.get("skipped_sell_at_limit_down") or 0),
            skipped_stock_status=int(data.get("skipped_stock_status") or 0),
            skipped_buy_participation=int(data.get("skipped_buy_participation") or 0),
            skipped_sell_participation=int(data.get("skipped_sell_participation") or 0),
            clipped_buy_participation=int(data.get("clipped_buy_participation") or 0),
            clipped_sell_participation=int(data.get("clipped_sell_participation") or 0),
            skipped_sell_below_min_lot=int(
                data.get("skipped_sell_below_min_lot") or 0
            ),
        )

    @classmethod
    def from_sim(cls, sim: Any) -> "SkipMetrics":
        # 当前 simulator 未拆涨跌停/状态；参与率跳过单独计数
        return cls(
            skipped_buy_at_limit_up=0,
            skipped_sell_at_limit_down=0,
            skipped_stock_status=0,
            skipped_buy_participation=int(getattr(sim, "buy_participation_skip", 0) or 0),
            skipped_sell_participation=int(
                getattr(sim, "sell_participation_skip", 0) or 0
            ),
            clipped_buy_participation=int(
                getattr(sim, "buy_participation_clipped", 0) or 0
            ),
            clipped_sell_participation=int(
                getattr(sim, "sell_participation_clipped", 0) or 0
            ),
            skipped_sell_below_min_lot=int(
                getattr(sim, "skipped_sell_below_min_lot", 0) or 0
            ),
        )


__all__ = [
    "EquityCurves",
    "TradeQualityMetrics",
    "SkipMetrics",
    "annualized_risk_ratios",
    "daily_returns",
    "trading_days_per_year",
]
