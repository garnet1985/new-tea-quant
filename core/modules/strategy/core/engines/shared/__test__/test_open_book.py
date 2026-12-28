"""期末未平仓：分界、盯市汇总、投资模拟剩余股数。"""
from types import SimpleNamespace

from core.modules.strategy.core.engines.price_factor.report_manager.price_metrics import (
    RoiDistribution,
)
from core.modules.strategy.core.engines.shared.open_book import (
    is_closed_trade,
    portfolio_open_days,
    present_line,
    summarize,
)
from core.modules.strategy.core.services.artifacts.tables.price_investments import (
    PriceInvestmentRow,
)


def test_max_holding_is_closed_and_boundary_is_not() -> None:
    closed = SimpleNamespace(
        exit_date="20240110", exit_reason="max_holding", lifecycle="complete"
    )
    boundary = SimpleNamespace(
        exit_date="20240110", exit_reason="simulate_end", lifecycle="complete"
    )
    still_open = SimpleNamespace(exit_date="", exit_reason="", lifecycle="open")
    assert is_closed_trade(closed) is True
    assert is_closed_trade(boundary) is False
    assert is_closed_trade(still_open) is False


def test_roi_distribution_keeps_max_holding() -> None:
    rows = [
        PriceInvestmentRow(
            exit_date="20240110",
            exit_reason="max_holding",
            lifecycle="complete",
            roi=0.1,
            result="win",
        ),
        PriceInvestmentRow(
            exit_date="20240110",
            exit_reason="simulate_end",
            lifecycle="complete",
            roi=0.5,
            result="win",
        ),
        PriceInvestmentRow(lifecycle="open", mark_roi=0.2, enter_date="20240102"),
    ]
    dist = RoiDistribution.compute(rows)
    assert dist.roi_distribution_sample_count == 1
    assert dist.roi_truncated_exit_count == 1


def test_summarize_median_days_and_mark_direction() -> None:
    book = summarize(
        entry_count=4,
        days=[1, 3, 10],
        mark_rois=[0.1, -0.2, 0.0],
        unrealized_pnl=-12.5,
        final_equity=100.0,
    )
    assert book.open_count == 3
    assert book.open_ratio == 0.75
    assert book.median_days == 3
    assert book.max_days == 10
    assert book.mark_up_count == 1
    assert book.mark_down_count == 1
    assert book.unrealized_equity_share == -0.125
    assert "未计入胜率" in present_line(book, with_mark_roi=True, with_money=True)
    assert "未计入胜率" in present_line(summarize(entry_count=1, days=[]))


def test_portfolio_open_days_use_remaining_shares() -> None:
    def trade(side, shares, day, inv="1"):
        return SimpleNamespace(
            entity_id="000001.SZ",
            investment_id=inv,
            shares=shares,
            date=day,
            is_buy=lambda: side == "buy",
            is_sell=lambda: side == "sell",
        )

    days = portfolio_open_days(
        [
            trade("buy", 100, "20240102"),
            trade("sell", 40, "20240105"),
            trade("buy", 50, "20240103", inv="2"),
            trade("sell", 50, "20240106", inv="2"),
        ],
        "20240112",
    )
    assert days == [10]
