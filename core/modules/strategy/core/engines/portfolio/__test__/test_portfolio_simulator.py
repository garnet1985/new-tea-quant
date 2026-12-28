"""PortfolioSimulator / AllocationStrategy / finalize 单测。"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.force_run

from core.modules.market_rules import MarketRules
from core.modules.strategy.core.engines.portfolio.allocation_strategy import (
    AllocationStrategy,
)
from core.modules.strategy.core.engines.portfolio.data_class import (
    Account,
    PortfolioEvent,
)
from core.modules.strategy.core.engines.portfolio.fee_calculator import FeeCalculator
from core.modules.strategy.core.engines.portfolio.report_manager import (
    ReportManager,
)
from core.modules.strategy.core.engines.portfolio.simulator import (
    PortfolioSimulator,
    index_closed_rois,
)
from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)


def _strategy_settings(**overrides) -> StrategySettings:
    raw = {
        "portfolio": {
            "initial_capital": 1_000_000,
            "allocation": {
                "mode": "equal_capital",
                "max_portfolio_size": 10,
                "lots_per_trade": 1,
                "kelly_fraction": 0.5,
                "skip_trade_when_insufficient": False,
            },
            "output": {"save_trades": True, "save_equity_curve": True},
        }
    }
    for key, value in overrides.items():
        if key == "allocation":
            raw["portfolio"]["allocation"].update(value)
        else:
            raw["portfolio"][key] = value
    settings = StrategySettings.from_dict(raw)
    settings.apply_defaults()
    return settings


def _allocation(**kwargs) -> AllocationStrategy:
    settings = _strategy_settings(**kwargs)
    MarketRules.mount("china_a_stock")
    return AllocationStrategy.create(
        settings=settings,
        fee_calculator=FeeCalculator(
            commission_rate=0.0,
            min_commission=0.0,
            stamp_duty_rate=0.0,
            transfer_fee_rate=0.0,
        ),
    )


def test_equal_capital_buys_per_slot_budget():
    alloc = _allocation(allocation={"max_portfolio_size": 10})
    account = Account(initial_cash=1_000_000, cash=1_000_000)
    # 100_000 / 10 = 10_000 股 → A 股整手 100 → 10000
    shares = alloc.calculate_shares_to_buy(account, buy_price=10.0, entity_id="600000.SH")
    assert shares == 10_000


def test_equal_capital_skips_when_cash_below_slot():
    alloc = _allocation(allocation={"max_portfolio_size": 10})
    account = Account(initial_cash=1_000_000, cash=50_000)
    shares = alloc.calculate_shares_to_buy(account, buy_price=10.0, entity_id="600000.SH")
    assert shares == 0


def test_equal_capital_suggestion_is_budget_over_price():
    """建议买入 = 每笔预算 ÷ 买价再折手，不因佣金变成 —。"""
    MarketRules.mount("china_a_stock")
    alloc = AllocationStrategy.create(
        settings=_strategy_settings(
            allocation={
                "max_portfolio_size": 10,
                "skip_trade_when_insufficient": True,
            }
        ),
        fee_calculator=FeeCalculator(
            commission_rate=0.00025,
            min_commission=5.0,
            stamp_duty_rate=0.001,
            transfer_fee_rate=0.0,
        ),
    )
    account = Account(initial_cash=1_000_000, cash=1_000_000)
    price = 18.51
    shares = alloc.suggest_shares(account, price, "688005.SH")
    assert shares == alloc.floor_shares(int(100_000 / price), "688005.SH")
    assert shares >= 200


def test_equal_shares_uses_lots_per_trade():
    alloc = _allocation(
        allocation={"mode": "equal_shares", "lots_per_trade": 2, "max_portfolio_size": 10}
    )
    account = Account(initial_cash=1_000_000, cash=1_000_000)
    shares = alloc.calculate_shares_to_buy(account, buy_price=10.0, entity_id="600000.SH")
    assert shares == 200


def test_suggest_shares_follows_allocation_mode():
    account = Account(initial_cash=1_000_000, cash=1_000_000)
    equal_cap = _allocation(allocation={"mode": "equal_capital", "max_portfolio_size": 10})
    assert equal_cap.suggest_shares(account, 10.0, "600000.SH") == 10_000
    equal_sh = _allocation(
        allocation={"mode": "equal_shares", "lots_per_trade": 2, "max_portfolio_size": 10}
    )
    assert equal_sh.suggest_shares(account, 10.0, "600000.SH") == 200
    kelly = _allocation(
        allocation={
            "mode": "kelly",
            "kelly_fraction": 0.5,
            "max_portfolio_size": 10,
            "default_cash": 8000,
            "default_shares": 300,
        }
    )
    assert kelly.suggest_shares(account, 10.0, "600000.SH", win_rate=None) == 800
    assert kelly.suggest_shares(account, 10.0, "600000.SH", win_rate=0.75) > 0
    assert kelly.suggest_shares(account, 10.0, "600000.SH", win_rate=0.4, payoff=1.0) == 0
    assert kelly.suggest_shares(account, 10.0, "600000.SH", win_rate=0.4, payoff=3.0) > 0


def test_simulator_buy_sell_realizes_hfq_roi_profit():
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(
        allocation=alloc, fee_calculator=fees, save_equity_curve=True
    )
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=10.0,
            entry_price_hfq=10.0,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=11.0,
            roi=0.1,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    assert result.completed_count == 1
    assert result.win_count == 1
    assert len(result.trades) == 2
    buy, sell = result.trades
    assert buy.is_buy()
    assert sell.is_sell()
    assert buy.shares == 50_000  # 500_000 / 10
    assert buy.entry_price_hfq == pytest.approx(10.0)
    assert sell.profit == pytest.approx(50_000.0)  # 50k * 1
    assert result.account.cash == pytest.approx(1_050_000.0)
    assert result.account.open_position_count() == 0
    assert len(result.equity_curve) >= 1


def test_partial_take_profit_keeps_the_rest_open():
    """只止盈一次、后面没有退出时，账户留下初始股数乘以剩余比例。"""
    alloc = _allocation(allocation={"max_portfolio_size": 10})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(
        allocation=alloc, fee_calculator=fees, save_equity_curve=False
    )
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=10.0,
            bar_volume=10_000_000,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=11.0,
            roi=0.1,
            exit_ratio=0.5,
            bar_volume=10_000_000,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    buy = next(trade for trade in result.trades if trade.is_buy())
    sell = next(trade for trade in result.trades if trade.is_sell())
    assert buy.shares == 10_000
    assert sell.shares == 5_000
    position = result.account.get_position("600000.SH")
    assert position is not None
    assert position.shares == 5_000
    assert result.completed_count == 0


def test_half_lot_take_profit_is_skipped_as_below_min_lot():
    """100 股的 50% 止盈不足一手：不成交，仓位不动，原因单独计数。"""
    alloc = _allocation(allocation={"max_portfolio_size": 10})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(
        allocation=alloc, fee_calculator=fees, save_equity_curve=False
    )
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=1000.0,
            bar_volume=10_000_000,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=1100.0,
            roi=0.1,
            exit_ratio=0.5,
            bar_volume=10_000_000,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    buys = [trade for trade in result.trades if trade.is_buy()]
    sells = [trade for trade in result.trades if trade.is_sell()]
    assert buys[0].shares == 100
    assert sells == []
    position = result.account.get_position("600000.SH")
    assert position is not None
    assert position.shares == 100
    assert result.skipped_sell_below_min_lot == 1
    assert result.skipped_sells == 0


def test_liquidity_split_exit_ratios_one_lot_via_unfilled_carry():
    """一手仓被流动性拆成 0.93+0.07：首日不足一手累计，次日凑满后整笔卖出。"""
    alloc = _allocation(allocation={"max_portfolio_size": 10, "mode": "equal_shares"})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(
        allocation=alloc, fee_calculator=fees, save_equity_curve=False
    )
    events = [
        PortfolioEvent(
            kind="buy",
            date="20230104",
            entity_id="000005.SZ",
            investment_id="1",
            price=1.87,
            bar_volume=10_000_000,
        ),
        PortfolioEvent(
            kind="sell",
            date="20230221",
            entity_id="000005.SZ",
            investment_id="1",
            price=1.80,
            roi=-0.04,
            exit_ratio=0.9315,
            goal_name="expiration",
        ),
        PortfolioEvent(
            kind="sell",
            date="20230222",
            entity_id="000005.SZ",
            investment_id="1",
            price=1.77,
            roi=-0.0535,
            exit_ratio=0.0685,
            goal_name="expiration",
        ),
    ]
    result = sim.run(events, initial_capital=100_000)
    buys = [trade for trade in result.trades if trade.is_buy()]
    sells = [trade for trade in result.trades if trade.is_sell()]
    assert buys[0].shares == 100
    assert len(sells) == 1
    assert sells[0].shares == 100
    assert sells[0].date == "20230222"
    assert result.account.get_position("000005.SZ") is None
    assert result.completed_count == 1
    assert result.skipped_sell_below_min_lot == 1


def test_simulator_goal_slices_flatten_without_leftover():
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(
        allocation=alloc, fee_calculator=fees, save_equity_curve=False
    )
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=10.0,
            bar_volume=10_000_000,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=9.0,
            roi=-0.04,
            exit_ratio=0.6,
            bar_volume=100,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240112",
            entity_id="600000.SH",
            investment_id="a",
            price=8.5,
            roi=-0.06,
            exit_ratio=0.4,
            bar_volume=100,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    sells = [t for t in result.trades if t.is_sell()]
    assert len(sells) == 2
    assert sells[0].shares + sells[1].shares == result.trades[0].shares
    assert result.completed_count == 1
    assert result.account.open_position_count() == 0


def test_size_sell_shares_floors_to_lot_then_flattens_odd_lot():
    alloc = _allocation()
    assert (
        alloc.size_sell_shares(
            remaining=52_000,
            initial_shares=52_000,
            exit_ratio=8194 / 52_000,
            entity_id="000488.SZ",
        )
        == 8100
    )
    assert (
        alloc.size_sell_shares(
            remaining=94,
            initial_shares=52_000,
            exit_ratio=0.01,
            entity_id="000488.SZ",
        )
        == 94
    )
    assert (
        alloc.size_sell_shares(
            remaining=43_900,
            initial_shares=52_000,
            exit_ratio=0.15,
            entity_id="000488.SZ",
        )
        == 7800
    )


def test_simulator_same_day_sell_then_buy_with_one_slot():
    """回放顺序是先卖后买：名额为 1 时，卖掉 A 的同一天可以买入 B。"""
    alloc = _allocation(allocation={"max_portfolio_size": 1})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees)
    events = [
        PortfolioEvent(
            kind="buy", date="20240103", entity_id="600000.SH", investment_id="a", price=10.0
        ),
        PortfolioEvent(
            kind="sell", date="20240110", entity_id="600000.SH", investment_id="a", price=10.0, roi=0.0
        ),
        PortfolioEvent(
            kind="buy", date="20240110", entity_id="600001.SH", investment_id="b", price=10.0
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    buys = [trade.entity_id for trade in result.trades if trade.is_buy()]
    assert buys == ["600000.SH", "600001.SH"]
    assert result.skipped_buys == 0


def test_simulator_same_investment_id_does_not_cross_entity_sell():
    """裸 investment_id 跨股碰撞时，不得用 B 的卖价平 A 的仓。"""
    alloc = _allocation(allocation={"max_portfolio_size": 10})
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees)
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="1",
            price=10.0,
        ),
        # 另一标的同号 sell：修复前会误平 600000
        PortfolioEvent(
            kind="sell",
            date="20240104",
            entity_id="000001.SZ",
            investment_id="1",
            price=100.0,
            roi=9.0,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="1",
            price=11.0,
            roi=0.1,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    assert result.skipped_sells == 1  # 000001 无对应 buy
    assert result.completed_count == 1
    sells = [t for t in result.trades if t.is_sell()]
    assert len(sells) == 1
    assert sells[0].entity_id == "600000.SH"
    assert sells[0].price == pytest.approx(11.0)  # 同股等价价 = 10 * (1 + 0.1)
    assert sells[0].profit == pytest.approx(result.trades[0].shares * 1.0)


def test_simulator_sell_uses_hfq_roi_not_event_price():
    """exit_raw 腰斩但 hfq ROI=0 → 现金回到本金，不是腰斩。"""
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0, min_commission=0.0, stamp_duty_rate=0.0, transfer_fee_rate=0.0
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees)
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=10.0,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=5.0,
            roi=0.0,
            exit_price_raw=5.0,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    assert result.completed_count == 1
    assert result.win_count == 0
    buy, sell = result.trades
    assert sell.profit == pytest.approx(0.0)
    assert sell.price == pytest.approx(10.0)
    assert sell.amount == pytest.approx(buy.amount)
    assert result.account.cash == pytest.approx(1_000_000.0)


def test_simulator_sell_follows_roi_even_when_exit_raw_disagrees():
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0, min_commission=0.0, stamp_duty_rate=0.0, transfer_fee_rate=0.0
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees)
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=20.0,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=22.0,
            roi=0.5,
            exit_price_raw=22.0,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    buy, sell = result.trades
    assert sell.profit == pytest.approx(buy.shares * 20.0 * 0.5)
    assert sell.price == pytest.approx(30.0)
    assert result.account.cash == pytest.approx(1_000_000.0 + buy.shares * 10.0)


def test_simulator_non_positive_event_price_still_closes_on_roi():
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0, min_commission=0.0, stamp_duty_rate=0.0, transfer_fee_rate=0.0
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees)
    events = [
        PortfolioEvent(
            kind="buy",
            date="20240103",
            entity_id="600000.SH",
            investment_id="a",
            price=10.0,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="a",
            price=-8.72,
            roi=0.0,
        ),
    ]
    result = sim.run(events, initial_capital=1_000_000)
    assert result.skipped_sells == 0
    assert result.completed_count == 1
    assert len(result.trades) == 2
    assert result.trades[1].profit == pytest.approx(0.0)
    assert result.account.cash == pytest.approx(1_000_000.0)
    assert result.account.open_position_count() == 0


def test_simulator_skips_sell_without_open_lot():
    alloc = _allocation()
    fees = FeeCalculator(
        commission_rate=0.0, min_commission=0.0, stamp_duty_rate=0.0, transfer_fee_rate=0.0
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees)
    events = [
        PortfolioEvent(
            kind="sell",
            date="20240110",
            entity_id="600000.SH",
            investment_id="ghost",
            price=11.0,
        ),
    ]
    result = sim.run(events, initial_capital=100_000)
    assert result.skipped_sells == 1
    assert result.trades == []


def test_report_manager_finalize_writes_files(tmp_path: Path):
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0, min_commission=0.0, stamp_duty_rate=0.0, transfer_fee_rate=0.0
    )
    result = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees).run(
        [
            PortfolioEvent(
                kind="buy",
                date="20240103",
                entity_id="600000.SH",
                investment_id="a",
                price=10.0,
                entry_price_hfq=10.0,
            ),
            PortfolioEvent(
                kind="sell",
                date="20240110",
                entity_id="600000.SH",
                investment_id="a",
                price=11.0,
                roi=0.1,
            ),
        ],
        initial_capital=1_000_000,
    )
    report = ReportManager(
        output_dir=tmp_path / "1",
        strategy_key="demo",
        strategy_path="demo/rsi",
        version_id=1,
        enum_version_id="3",
    ).finalize(
        result,
        period={"start_date": "20240101", "end_date": "20240131"},
        # 空日历 → 盯市跳过，本测只断言成交落盘与成本曲线期末
        load_open_dates=lambda *_args, **_kwargs: [],
        load_risk_free_overnight=lambda *_args, **_kwargs: {},
    )
    assert report["success"] is True
    assert report["version_id"] == "1"
    assert report["capitalMetrics"]["totalTrades"] >= 2
    assert report["capitalMetrics"]["winTrades"] == 1
    assert len(report["capitalMetrics"]["equityCurveLabels"]) >= 2
    assert (tmp_path / "1" / "trades.json").is_file()
    assert (tmp_path / "1" / "equity_curve.json").is_file()
    assert (tmp_path / "1" / "overall_report.json").is_file()
    assert (tmp_path / "1" / "entity_list.json").is_file()
    assert (tmp_path / "1" / "performance.json").is_file()
    assert report["summary"]["completed_investments"] == 1
    assert report["summary"]["total_return"] == pytest.approx(0.05)
    assert report["summary"]["final_total_equity"] == pytest.approx(1_050_000.0)
    assert report["summary"]["sharpe_ratio"] is None
    assert report["summary"]["sortino_ratio"] is None
    assert report["capitalMetrics"]["sharpeRatio"] is None


def test_index_closed_rois_keeps_same_id_on_different_stocks():
    events = [
        PortfolioEvent(
            kind="sell",
            date="20240103",
            entity_id="600000.SH",
            investment_id="1",
            price=11.0,
            roi=0.1,
            exit_ratio=1.0,
        ),
        PortfolioEvent(
            kind="sell",
            date="20240104",
            entity_id="000001.SZ",
            investment_id="1",
            price=8.0,
            roi=-0.2,
            exit_ratio=1.0,
        ),
    ]
    closed = index_closed_rois(events)
    assert len(closed) == 2
    assert {round(roi, 6) for _day, roi in closed} == {0.1, -0.2}


def test_kelly_uses_default_cash_until_a_sample_exists():
    alloc = _allocation(
        allocation={
            "mode": "kelly",
            "kelly_fraction": 0.5,
            "default_cash": 5000,
            "default_shares": 300,
            "max_portfolio_size": 10,
        }
    )
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees, save_equity_curve=False)
    result = sim.run(
        [
            PortfolioEvent(
                kind="buy",
                date="20240103",
                entity_id="600000.SH",
                investment_id="a",
                price=10.0,
            ),
            PortfolioEvent(
                kind="sell",
                date="20240108",
                entity_id="600000.SH",
                investment_id="a",
                price=12.0,
                roi=0.2,
                exit_ratio=1.0,
            ),
            PortfolioEvent(
                kind="buy",
                date="20240110",
                entity_id="600001.SH",
                investment_id="b",
                price=10.0,
            ),
        ],
        initial_capital=100_000,
    )
    buys = [trade for trade in result.trades if trade.is_buy()]
    assert len(buys) == 2
    assert buys[0].shares == 500
    assert buys[1].shares == 5000


def test_kelly_does_not_use_default_when_edge_is_not_positive():
    alloc = _allocation(
        allocation={
            "mode": "kelly",
            "kelly_fraction": 0.5,
            "default_cash": 5000,
            "max_portfolio_size": 10,
        }
    )
    fees = FeeCalculator(
        commission_rate=0.0,
        min_commission=0.0,
        stamp_duty_rate=0.0,
        transfer_fee_rate=0.0,
    )
    sim = PortfolioSimulator.create(allocation=alloc, fee_calculator=fees, save_equity_curve=False)
    result = sim.run(
        [
            PortfolioEvent(
                kind="buy",
                date="20240103",
                entity_id="600000.SH",
                investment_id="a",
                price=10.0,
            ),
            PortfolioEvent(
                kind="sell",
                date="20240108",
                entity_id="600000.SH",
                investment_id="a",
                price=8.0,
                roi=-0.2,
                exit_ratio=1.0,
            ),
            PortfolioEvent(
                kind="buy",
                date="20240110",
                entity_id="600001.SH",
                investment_id="b",
                price=10.0,
            ),
        ],
        initial_capital=100_000,
    )
    buys = [trade for trade in result.trades if trade.is_buy()]
    assert len(buys) == 1
    assert buys[0].shares == 500


def test_simulator_on_progress_ticks_by_timeline_date():
    """回放进度按事件序去重日期推进（非整段 0/1）。"""
    alloc = _allocation(allocation={"max_portfolio_size": 2})
    fees = FeeCalculator(
        commission_rate=0.0, min_commission=0.0, stamp_duty_rate=0.0, transfer_fee_rate=0.0
    )
    ticks = []

    def on_progress(done, total, description):
        ticks.append((done, total, description))

    PortfolioSimulator.create(allocation=alloc, fee_calculator=fees).run(
        [
            PortfolioEvent(
                kind="buy",
                date="20240103",
                entity_id="600000.SH",
                investment_id="a",
                price=10.0,
                entry_price_hfq=10.0,
            ),
            PortfolioEvent(
                kind="sell",
                date="20240103",
                entity_id="600000.SH",
                investment_id="a",
                price=11.0,
                roi=0.1,
            ),
            PortfolioEvent(
                kind="buy",
                date="20240110",
                entity_id="600001.SH",
                investment_id="b",
                price=10.0,
                entry_price_hfq=10.0,
            ),
        ],
        initial_capital=1_000_000,
        on_progress=on_progress,
    )
    assert ticks[0] == (1, 2, "回放 20240103")
    assert ticks[-1][0] == 2
    assert ticks[-1][1] == 2
    assert "20240110" in ticks[-1][2]
