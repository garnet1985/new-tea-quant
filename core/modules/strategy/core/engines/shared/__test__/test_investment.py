#!/usr/bin/env python3
"""Investment 生命周期反应 API 单元测试。"""

from __future__ import annotations

import unittest
from typing import Any

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.engines.shared.data_class import (
    Investment,
    Lifecycle,
)
from core.modules.strategy.core.engines.shared.data_class.opportunity import Opportunity, StockInfo
from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)
from core.modules.strategy.core.hooks.base import StrategyHooks
from core.modules.strategy.core.hooks.hook_params import StrategyContext
from core.modules.strategy.core.hooks.runtime import StrategyHookRuntime


OPEN_DATES = ("20240102", "20240103", "20240104", "20240105", "20240108")


def _bar(
    date: str,
    *,
    o: float,
    h: float,
    low: float,
    c: float,
    pre_close: float | None = None,
    raw: dict | None = None,
    hfq: dict | None = None,
    adj_factor: float | None = None,
    volume: float | None = None,
) -> dict:
    row = {"date": date, "open": o, "high": h, "low": low, "close": c}
    if pre_close is not None:
        row["pre_close"] = pre_close
    if volume is not None:
        row["volume"] = volume
    ohlc = {k: row[k] for k in ("open", "high", "low", "close", "pre_close") if k in row}
    row["raw"] = dict(raw) if raw is not None else dict(ohlc)
    row["hfq"] = dict(hfq) if hfq is not None else dict(ohlc)
    row["adj_factor"] = 1.0 if adj_factor is None else float(adj_factor)
    return row


def _tick(
    date: str,
    *,
    o: float,
    h: float,
    low: float,
    c: float,
    pre_close: float | None = None,
    raw: dict | None = None,
    hfq: dict | None = None,
    adj_factor: float | None = None,
    volume: float | None = None,
):
    """返回 (as_of, bar)。"""
    return date, _bar(
        date,
        o=o,
        h=h,
        low=low,
        c=c,
        pre_close=pre_close,
        raw=raw,
        hfq=hfq,
        adj_factor=adj_factor,
        volume=volume,
    )


def _react(inv: Investment, tick) -> bool:
    """镜像 InvestmentTracker 分桶调用；True=仍 live。"""
    as_of, bar = tick
    if inv.lifecycle == Lifecycle.COMPLETE:
        return False
    if inv.lifecycle == Lifecycle.PENDING_TO_ENTER:
        inv.try_enter(as_of, bar)
    elif inv.lifecycle == Lifecycle.PENDING_TO_EXIT:
        inv.try_exit(as_of, bar)
    elif inv.lifecycle == Lifecycle.OPEN:
        inv.check_targets(as_of, bar)
    return inv.lifecycle != Lifecycle.COMPLETE


def _settings(**overrides) -> StrategySettings:
    raw: dict = {
        "simulation": {
            "execution": {
                "mode": "entity_based",
            },
            "assumption": {
                "template": "none",
                "tradability": {
                    "enter_price": "next_open",
                    "exit_price": "close",
                    "edges": {
                        "allow_enter_at_limit_up": False,
                        "allow_exit_at_limit_down": False,
                    },
                },
            },
            "risk_control": {},
        },
        "goal": {
            "stop_loss": {"stages": [{"ratio": -0.2, "close_invest": True}]},
            "take_profit": {"stages": [{"ratio": 0.2, "close_invest": True}]},
            "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        },
    }
    for key, value in overrides.items():
        if key == "simulation" and isinstance(value, dict):
            sim = raw.setdefault("simulation", {})
            for nested_key, nested_value in value.items():
                if nested_key == "edges" and isinstance(nested_value, dict):
                    tradability = (
                        sim.setdefault("assumption", {})
                        .setdefault("tradability", {})
                    )
                    edges = tradability.setdefault("edges", {})
                    edges.update(nested_value)
                elif nested_key in {"enter_price", "exit_price", "monitor_price"}:
                    tradability = (
                        sim.setdefault("assumption", {})
                        .setdefault("tradability", {})
                    )
                    tradability[nested_key] = nested_value
                else:
                    sim[nested_key] = nested_value
        elif key == "goal" and isinstance(value, dict):
            block = raw.setdefault("goal", {})
            block.update(value)
        else:
            raw[key] = value
    settings = StrategySettings(raw_settings=raw)
    settings.apply_defaults()
    return settings


def _inv(
    opp: Opportunity,
    settings: StrategySettings,
    *,
    status_tags_provider=None,
    hook_runtime=None,
) -> Investment:
    opp.market_id = "china_a_stock"
    return Investment.create_from_opportunity(
        opp,
        settings=settings,
        open_dates=OPEN_DATES,
        status_tags_provider=status_tags_provider,
        hook_runtime=hook_runtime,
    )


class TestInvestmentFromOpportunity(unittest.TestCase):
    def test_from_opportunity_copies_signal_fields(self) -> None:
        opp = Opportunity(
            stock=StockInfo(id="600000.SH", name="浦发银行"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, _settings())
        self.assertEqual(inv.trigger_date, "20240102")
        self.assertEqual(inv.trigger_price, 10.0)
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_ENTER)
        self.assertEqual(inv.holding.window_days, 30)
        self.assertIsNotNone(inv.settings)


class TestInvestmentTick(unittest.TestCase):
    def test_next_open_entry_and_t_plus_one_settlement_gate(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)

        self.assertTrue(_react(inv, _tick("20240103", o=10.5, h=11, low=9.5, c=10.8)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.date, "20240103")

        # T+0: settlement gate blocks stop on entry day
        self.assertTrue(_react(inv, _tick("20240103", o=10.5, h=11, low=8.0, c=9.0)))

        self.assertFalse(_react(inv, _tick("20240104", o=9.5, h=10, low=7.5, c=8.0)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "stop_loss")


class TestInvestmentTakeProfit(unittest.TestCase):
    def test_take_profit_trigger(self) -> None:
        settings = _settings(goal={"take_profit": {"stages": [{"ratio": 0.1, "close_invest": True}]}})
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240103", o=10, h=11, low=9.5, c=10))
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=12.0, low=9.8, c=11.5)))
        self.assertEqual(inv.exit_info.reason, "take_profit")


class TestInvestmentExpiration(unittest.TestCase):
    def test_expiration_open_day(self) -> None:
        settings = _settings(
            goal={"expiration": {"fixed_window_in_days": 2, "mode": "open_day"}},
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240103", o=10, h=10.5, low=9.8, c=10.2))
        self.assertFalse(_react(inv, _tick("20240104", o=10.2, h=10.5, low=10.0, c=10.3)))
        self.assertEqual(inv.exit_info.reason, "expired")

    def test_liquidity_clip_retries_until_flat_then_sets_result(self) -> None:
        """流动性砍量后跨 bar 继续卖；持仓归零才有 result。"""
        settings = _settings(
            simulation={
                "assumption": {
                    "template": "none",
                    "tradability": {
                        "enter_price": "next_open",
                        "exit_price": "close",
                        "liquidity": {
                            "max_participation_rate": 0.1,
                            "participation_on_exceed": "clip",
                        },
                    },
                },
            },
            goal={
                "stop_loss": {"stages": [{"ratio": -0.9, "close_invest": True}]},
                "take_profit": {"stages": [{"ratio": 0.9, "close_invest": True}]},
                "expiration": {"fixed_window_in_days": 2, "mode": "open_day"},
            },
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10, volume=10_000),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        self.assertTrue(
            _react(inv, _tick("20240103", o=10, h=10.5, low=9.8, c=10.2, volume=10_000))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.runtime_state.liquidity_share_basis, 1000.0)

        still_live = _react(
            inv, _tick("20240104", o=10.2, h=10.5, low=10.0, c=10.3, volume=5_000)
        )
        self.assertTrue(still_live)
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_EXIT)
        self.assertIsNone(inv.outcome.result)
        self.assertEqual(len(inv.completed_goals), 1)
        self.assertAlmostEqual(inv.completed_goals[0]["exit_ratio"], 0.5)
        self.assertAlmostEqual(inv.runtime_state.remaining_ratio, 0.5)

        self.assertFalse(
            _react(inv, _tick("20240105", o=10.3, h=10.6, low=10.1, c=10.4, volume=5_000))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "expired")
        self.assertEqual(len(inv.completed_goals), 2)
        self.assertAlmostEqual(inv.runtime_state.remaining_ratio, 0.0)
        self.assertIsNotNone(inv.outcome.result)
        self.assertAlmostEqual(
            sum(float(g["exit_ratio"]) for g in inv.completed_goals), 1.0
        )


class TestInvestmentToOpportunity(unittest.TestCase):
    def test_to_opportunity_strips_runtime_results(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH", name="浦发银行"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
            trigger_price_raw=20.0,
        )
        inv = _inv(opp, settings)
        inv.meta.opportunity_id = "opp-1"
        _react(inv, _tick("20240103", o=10.5, h=11, low=9.5, c=10.8))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)

        projected = inv.to_opportunity()
        self.assertIsInstance(projected, Opportunity)
        self.assertNotIsInstance(projected, Investment)
        self.assertEqual(projected.meta.opportunity_id, "opp-1")
        self.assertEqual(projected.trigger_price_raw, 20.0)
        self.assertFalse(hasattr(projected, "runtime_state") and projected.__dict__.get("runtime_state"))
        dumped = projected.to_dict()
        self.assertNotIn("runtime_state", dumped)
        self.assertNotIn("deps", dumped)
        self.assertNotIn("entry", dumped)


class TestInvestmentRawPrices(unittest.TestCase):
    def test_entry_and_exit_record_raw_from_bar(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar(
                "20240102",
                o=10,
                h=11,
                low=9,
                c=10,
                raw={"open": 20, "high": 22, "low": 18, "close": 20},
            ),
            trigger_date="20240102",
            trigger_price=10.0,
            trigger_price_raw=20.0,
        )
        inv = _inv(opp, settings)
        inv.meta.opportunity_id = "1"
        self.assertEqual(inv.trigger_price_raw, 20.0)

        self.assertTrue(
            _react(inv, 
                _tick(
                    "20240103",
                    o=10.5,
                    h=11,
                    low=9.5,
                    c=10.8,
                    raw={"open": 21.0, "high": 22, "low": 19, "close": 21.5},
                )
            )
        )
        self.assertEqual(inv.entry.price, 10.5)
        self.assertEqual(inv.entry.price_raw, 21.0)
        self.assertEqual(inv.entry.price_hfq, 10.5)

        self.assertFalse(
            _react(inv, 
                _tick(
                    "20240104",
                    o=9.5,
                    h=10,
                    low=7.5,
                    c=8.0,
                    raw={"open": 19, "high": 20, "low": 15, "close": 16.0},
                )
            )
        )
        self.assertAlmostEqual(inv.exit_info.price, 8.4)
        self.assertAlmostEqual(inv.exit_info.price_raw, 16.8)
        self.assertAlmostEqual(inv.exit_info.price_hfq, 8.4)
        self.assertAlmostEqual(inv.completed_goals[0]["price_raw"], 16.8)
        self.assertAlmostEqual(inv.completed_goals[0]["price_hfq"], 8.4)

        from core.modules.strategy.core.engines.shared.enum_result_contract import (
            EnumResult,
        )

        row = EnumResult.from_investment(inv)
        self.assertEqual(row.trigger_price_raw, 20.0)
        self.assertEqual(row.entry_price_raw, 21.0)
        self.assertAlmostEqual(row.exit_price_raw, 16.8)
        self.assertEqual(row.entry_price_hfq, 10.5)
        self.assertAlmostEqual(row.exit_price_hfq, 8.4)


class TestInvestmentHfqRoiAndStops(unittest.TestCase):
    def test_split_does_not_trip_ratio_stop_or_fake_loss(self) -> None:
        """10 送 10：qfq/raw 腰斩，hfq 持平 → 不止损，ROI=0。"""
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
            trigger_price_raw=10.0,
            trigger_price_hfq=10.0,
        )
        inv = _inv(opp, settings)

        self.assertTrue(
            _react(
                inv,
                _tick(
                    "20240103",
                    o=10.0,
                    h=10.5,
                    low=9.8,
                    c=10.2,
                    raw={"open": 10.0, "high": 10.5, "low": 9.8, "close": 10.2},
                    hfq={"open": 10.0, "high": 10.5, "low": 9.8, "close": 10.2},
                    adj_factor=1.0,
                ),
            )
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.price, 10.0)
        self.assertEqual(inv.entry.price_raw, 10.0)
        self.assertEqual(inv.entry.price_hfq, 10.0)

        still_open = _react(
            inv,
            _tick(
                "20240104",
                o=5.0,
                h=5.2,
                low=4.8,
                c=5.0,
                raw={"open": 5.0, "high": 5.2, "low": 4.8, "close": 5.0},
                hfq={"open": 10.0, "high": 10.4, "low": 9.6, "close": 10.0},
                adj_factor=2.0,
            ),
        )
        self.assertTrue(still_open)
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)

        inv.settle("20240104", _bar(
            "20240104",
            o=5.0,
            h=5.2,
            low=4.8,
            c=5.0,
            raw={"open": 5.0, "high": 5.2, "low": 4.8, "close": 5.0},
            hfq={"open": 10.0, "high": 10.4, "low": 9.6, "close": 10.0},
            adj_factor=2.0,
        ))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.price, 5.0)
        self.assertEqual(inv.exit_info.price_raw, 5.0)
        self.assertEqual(inv.exit_info.price_hfq, 10.0)
        self.assertAlmostEqual(inv.outcome.weighted_roi, 0.0, places=6)
        self.assertEqual(inv.outcome.result.value, "win")


class TestGoalSettingsExpiration(unittest.TestCase):
    def test_parse_expiration_mode(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {"expiration": {"fixed_window_in_days": 10, "mode": "trading_day"}},
            }
        )
        exp = settings.goal.expiration
        self.assertIsNotNone(exp)
        assert exp is not None
        self.assertEqual(exp.mode, "trading_day")


class TestInvestmentLimitTradability(unittest.TestCase):
    def test_buy_blocked_at_one_word_limit_up_then_retries_next_day(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)

        # 次日一字涨停（pre_close=10 → limit_up=11）→ 不买
        self.assertTrue(
            _react(inv, _tick("20240103", o=11.0, h=11.0, low=11.0, c=11.0, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_ENTER)

        # 再下一日开盘未涨停 → 买入
        self.assertTrue(
            _react(inv, _tick("20240104", o=10.5, h=11.0, low=10.0, c=10.8, pre_close=11.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.date, "20240104")
        self.assertEqual(inv.entry.price, 10.5)

    def test_buy_allowed_on_regular_limit_up_open(self) -> None:
        """开盘贴涨停但非一字（盘中有更低价）仍可按开盘价买入。"""
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        self.assertTrue(
            _react(inv, _tick("20240103", o=11.0, h=11.0, low=10.5, c=11.0, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.date, "20240103")
        self.assertEqual(inv.entry.price, 11.0)
        self.assertFalse(bool(inv.entry.at_limit))

    def test_allow_enter_at_limit_up_fills(self) -> None:
        settings = _settings(
            simulation={
                "edges": {
                    "allow_enter_at_limit_up": True,
                    "allow_exit_at_limit_down": False,
                }
            }
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        self.assertTrue(
            _react(inv, _tick("20240103", o=11.0, h=11.0, low=10.8, c=11.0, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.price, 11.0)

    def test_sell_blocked_at_one_word_limit_down_then_retries(self) -> None:
        settings = _settings(
            goal={"stop_loss": {"stages": [{"ratio": -0.05, "close_invest": True}]}}
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240103", o=10.0, h=10.5, low=9.8, c=10.0, pre_close=10.0))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)

        # T+1：触发止损，但一字跌停（pre=10 → down=9，OHLC 全 9）→ 挂起
        self.assertTrue(
            _react(inv, _tick("20240104", o=9.0, h=9.0, low=9.0, c=9.0, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_EXIT)
        self.assertFalse(bool(inv.exit_info.date))
        self.assertEqual(inv.pending_exit.kind, "fill_retry")

        # 次日收盘离开跌停 → 卖出
        self.assertFalse(
            _react(inv, _tick("20240105", o=9.2, h=9.5, low=9.1, c=9.3, pre_close=9.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "stop_loss")
        self.assertAlmostEqual(inv.exit_info.price, 9.2)

    def test_sell_allowed_on_regular_limit_down_close(self) -> None:
        """普通收盘跌停（盘中有高于跌停价）仍可卖出，成交在止损档位。"""
        settings = _settings(
            goal={"stop_loss": {"stages": [{"ratio": -0.05, "close_invest": True}]}}
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240103", o=10.0, h=10.5, low=9.8, c=10.0, pre_close=10.0))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)

        # 收盘 9.0 贴跌停，但 open/high 高于跌停 → 不成一字，当日卖出
        self.assertFalse(
            _react(inv, _tick("20240104", o=9.8, h=9.9, low=9.0, c=9.0, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "stop_loss")
        self.assertAlmostEqual(inv.exit_info.price, 9.5)
        self.assertFalse(bool(inv.exit_info.at_limit))

    def test_missing_pre_close_does_not_block(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        # 开盘 11 若无 pre_close 则无法判涨停 → 允许成交
        self.assertTrue(_react(inv, _tick("20240103", o=11.0, h=11.0, low=10.5, c=11.0)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertIsNone(inv.entry.at_limit)
        self.assertIsNone(inv.entry.prev_close)

    def test_fill_stamps_limit_flags_on_entry_and_exit(self) -> None:
        settings = _settings(
            simulation={
                "edges": {
                    "allow_enter_at_limit_up": True,
                    "allow_exit_at_limit_down": True,
                }
            },
            goal={"stop_loss": {"stages": [{"ratio": -0.05, "close_invest": True}]}},
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        inv.meta.opportunity_id = "opp-limit-stamp"
        # 一字涨停日买入（allow=True）→ 成交并 stamp at_limit
        _react(inv, _tick("20240103", o=11.0, h=11.0, low=11.0, c=11.0, pre_close=10.0))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertTrue(inv.entry.at_limit)
        self.assertEqual(inv.entry.prev_close, 10.0)

        # 一字跌停日卖出（allow=True）→ 成交并 stamp at_limit
        self.assertFalse(
            _react(inv, _tick("20240104", o=9.0, h=9.0, low=9.0, c=9.0, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertTrue(inv.exit_info.at_limit)
        self.assertEqual(inv.exit_info.prev_close, 10.0)

        from core.modules.strategy.core.engines.shared.enum_result_contract import (
            EnumResult,
        )

        row = EnumResult.from_investment(inv)
        self.assertTrue(row.enter_at_limit)
        self.assertTrue(row.exit_at_limit)


class _FixedStatusTags:
    """测试用 status_tags_provider：固定返回给定 tags。"""

    def __init__(self, tags_by_date: dict[str, list[str]]) -> None:
        self._tags_by_date = tags_by_date

    def status_tags_at(self, entity_id: str, trade_date: str) -> list[str]:
        return list(self._tags_by_date.get(str(trade_date), []))


class TestInvestmentStStatusTagsLimit(unittest.TestCase):
    def test_st_day_uses_five_percent_band_for_buy_block(self) -> None:
        """ST 日：pre_close=10 → 涨停 10.5；一字涨停应被挡，非一字可买。"""
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        provider = _FixedStatusTags({"20240103": ["st"], "20240104": ["st"]})
        inv = _inv(opp, settings, status_tags_provider=provider)

        # 无 ST 时 10.5 不是 10% 涨停；有 ST 时是 5% 一字涨停 → 不买
        self.assertTrue(
            _react(inv, _tick("20240103", o=10.5, h=10.5, low=10.5, c=10.5, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_ENTER)

        self.assertTrue(
            _react(inv, _tick("20240104", o=10.4, h=10.6, low=10.2, c=10.5, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.price, 10.4)

    def test_without_provider_ten_percent_band(self) -> None:
        """无 provider 时仍按主板 10%：开盘 10.5 可买。"""
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        self.assertTrue(
            _react(inv, _tick("20240103", o=10.5, h=10.8, low=10.2, c=10.6, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.entry.price, 10.5)

    def test_st_day_sell_block_at_five_percent_down(self) -> None:
        settings = _settings(
            goal={"stop_loss": {"stages": [{"ratio": -0.02, "close_invest": True}]}}
        )
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        provider = _FixedStatusTags(
            {
                "20240103": [],
                "20240104": ["st"],
                "20240105": ["st"],
            }
        )
        inv = _inv(opp, settings, status_tags_provider=provider)
        _react(inv, _tick("20240103", o=10.0, h=10.2, low=9.9, c=10.0, pre_close=10.0))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)

        # ST 跌停 = 9.5；一字跌停 → 挂起
        self.assertTrue(
            _react(inv, _tick("20240104", o=9.5, h=9.5, low=9.5, c=9.5, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_EXIT)

        self.assertFalse(
            _react(inv, _tick("20240105", o=9.6, h=9.7, low=9.55, c=9.6, pre_close=9.5))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.price, 9.6)

    def test_enum_output_stamps_stock_status_at_trigger(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        provider = _FixedStatusTags({"20240102": ["st", "star_st"]})
        inv = _inv(opp, settings, status_tags_provider=provider)
        inv.meta.opportunity_id = "opp-st-stamp"

        self.assertEqual(inv.status_tags_at_trigger(), ("st", "star_st"))
        self.assertEqual(
            inv.metadata[Opportunity.STATUS_AT_TRIGGER_KEY], ["st", "star_st"]
        )
        # 源 Opportunity 同步打标
        self.assertEqual(opp.status_tags_at_trigger(), ("st", "star_st"))

        from core.modules.strategy.core.engines.shared.enum_result_contract import (
            EnumResult,
        )

        # 需 entry/exit 结构：走一轮最小成交
        _react(inv, _tick("20240103", o=10.0, h=10.5, low=9.8, c=10.2, pre_close=10.0))
        row = EnumResult.from_investment(inv)
        self.assertEqual(row.stock_status_at_trigger, ("st", "star_st"))
        projected = row.to_opportunity()
        self.assertEqual(projected.status_tags_at_trigger(), ("st", "star_st"))

    def test_without_provider_does_not_stamp_status_key(self) -> None:
        settings = _settings()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        self.assertNotIn(Opportunity.STATUS_AT_TRIGGER_KEY, inv.metadata)
        self.assertEqual(inv.status_tags_at_trigger(), ())


class TestPendingExitKind(unittest.TestCase):
    def test_next_open_exit_defers_then_fills_at_open(self) -> None:
        settings = _settings(
            simulation={
                "enter_price": "close",
                "exit_price": "next_open",
            },
            goal={
                "stop_loss": {"stages": [{"ratio": -0.05, "close_invest": True}]},
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("take_profit", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        _react(inv, _tick("20240103", o=10, h=10.5, low=9.8, c=10))
        self.assertFalse(
            _react(inv, _tick("20240104", o=9.8, h=9.9, low=9.0, c=9.2, pre_close=10.0))
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "stop_loss")
        self.assertAlmostEqual(inv.exit_info.price, 9.5)
        self.assertEqual(inv.exit_info.date, "20240104")

    def test_next_open_defer_blocked_at_open_retries_open(self) -> None:
        settings = _settings(
            simulation={
                "enter_price": "close",
                "exit_price": "next_open",
            },
            goal={
                "expiration": {"fixed_window_in_days": 3, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("take_profit", None)
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=10.5, low=9.8, c=10))
        _react(inv, _tick("20240104", o=9.8, h=9.9, low=9.0, c=9.2, pre_close=10.0))
        assert inv.pending_exit is not None
        self.assertEqual(inv.pending_exit.kind, "next_open_defer")
        # 次日一字跌停（pre=9.2 → down=8.28）→ 开盘卖不出，继续挂
        self.assertTrue(
            _react(
                inv, _tick("20240105", o=8.28, h=8.28, low=8.28, c=8.28, pre_close=9.2)
            )
        )
        self.assertEqual(inv.lifecycle, Lifecycle.PENDING_TO_EXIT)
        self.assertEqual(inv.pending_exit.kind, "next_open_defer")
        self.assertFalse(
            _react(inv, _tick("20240108", o=8.5, h=8.7, low=8.4, c=8.6, pre_close=8.28))
        )
        self.assertEqual(inv.exit_info.price, 8.5)


class _TagProvider:
    def __init__(self, mapping):
        self.mapping = mapping

    def status_tags_at(self, entity_id: str, trade_date: str):
        return list(self.mapping.get((entity_id, trade_date), ()))


class TestInvestmentForceExit(unittest.TestCase):
    def test_force_exit_on_st_tag(self) -> None:
        settings = _settings(
            simulation={
                "risk_control": {"force_exit_when": ["st"]},
                "enter_price": "close",
                "exit_price": "close",
            },
            goal={
                "stop_loss": None,
                "take_profit": None,
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        # goal None override may not work via _settings — clear stages after
        settings.raw_settings["goal"] = {
            "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        }
        settings.apply_defaults()

        provider = _TagProvider({("600000.SH", "20240104"): ("st",)})
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, status_tags_provider=provider)

        self.assertTrue(_react(inv, _tick("20240102", o=10, h=11, low=9, c=10)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        # T+1 settlement day
        self.assertTrue(_react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5)))
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=11, low=9, c=9.5)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "stock_status:st")
        self.assertEqual(inv.exit_info.price, 9.5)

    def test_force_exit_partial_ratio_stays_open(self) -> None:
        settings = _settings(
            simulation={
                "risk_control": {
                    "force_exit_when": [
                        {"status": "st", "close_invest": False, "exit_ratio": 0.5},
                    ]
                },
                "enter_price": "close",
                "exit_price": "close",
            },
        )
        settings.raw_settings["goal"] = {
            "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        }
        settings.apply_defaults()

        provider = _TagProvider({("600000.SH", "20240104"): ("st",)})
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, status_tags_provider=provider)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        self.assertTrue(_react(inv, _tick("20240104", o=10, h=11, low=9, c=9.0)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(len(inv.completed_goals), 1)
        self.assertEqual(inv.completed_goals[0]["exit_ratio"], 0.5)
        self.assertEqual(inv.completed_goals[0]["reason"], "stock_status:st")
        self.assertIn("st", inv.runtime_state.triggered_force_exit_tags)
        # 同一 tag 不再二次触发
        self.assertTrue(_react(inv, _tick("20240105", o=10, h=11, low=9, c=9.0)))
        self.assertEqual(len(inv.completed_goals), 1)

    def test_delisted_exit_uses_last_tradable_close(self) -> None:
        settings = _settings(
            simulation={
                "enter_price": "close",
                "exit_price": "close",
                "assumption": {
                    "template": "none",
                    "tradability": {
                        "enter_price": "close",
                        "exit_price": "close",
                        "delisted_exit_price": "last_tradable_close",
                    },
                },
            },
        )
        settings.raw_settings["goal"] = {
            "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        }
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH", delist_date="20240105"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        _react(inv, _tick("20240104", o=10, h=11, low=9, c=12.0))
        self.assertFalse(_react(inv, _tick("20240105", o=10, h=11, low=9, c=1.0)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "stock_status:delisted")
        # 定价用上一根 close=12，不是退市日 close=1
        self.assertEqual(inv.exit_info.price, 12.0)
        self.assertEqual(inv.exit_info.date, "20240104")

    def test_delisted_exit_same_tick_close(self) -> None:
        settings = _settings(
            simulation={
                "assumption": {
                    "template": "none",
                    "tradability": {
                        "enter_price": "close",
                        "exit_price": "close",
                        "delisted_exit_price": "same_tick_close",
                    },
                },
            },
        )
        settings.raw_settings["goal"] = {
            "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        }
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH", delist_date="20240105"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        _react(inv, _tick("20240104", o=10, h=11, low=9, c=12.0))
        self.assertFalse(_react(inv, _tick("20240105", o=10, h=11, low=9, c=3.0)))
        self.assertEqual(inv.exit_info.price, 3.0)
        self.assertEqual(inv.exit_info.date, "20240105")


class TestInvestmentMultiStageGoals(unittest.TestCase):
    def test_two_stage_take_profit_same_bar(self) -> None:
        """high 同时触及两档：同 tick 先平 50% 再清仓。"""
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {"ratio": 0.1, "exit_ratio": 0.5},
                        {"ratio": 0.2, "close_invest": True},
                    ]
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        # 去掉默认 stop_loss，避免干扰
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        # entry=10; 10%→11, 20%→12；high=12.5 两档同日
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=12.5, low=10, c=12)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(len(inv.completed_goals), 2)
        self.assertAlmostEqual(inv.completed_goals[0]["exit_ratio"], 0.5)
        self.assertAlmostEqual(inv.completed_goals[1]["exit_ratio"], 0.5)
        self.assertEqual(inv.completed_goals[0]["reason"], "take_profit")
        self.assertAlmostEqual(inv.runtime_state.remaining_ratio, 0.0)

    def test_two_stage_absolute_exit_ratios_without_close_invest(self) -> None:
        """两档 exit_ratio 各 0.5 = 各平总仓 50%，应完全平仓（不是剩 25%）。"""
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {"ratio": 0.1, "exit_ratio": 0.5},
                        {"ratio": 0.2, "exit_ratio": 0.5},
                    ]
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=12.5, low=10, c=12)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(len(inv.completed_goals), 2)
        self.assertAlmostEqual(inv.completed_goals[0]["exit_ratio"], 0.5)
        self.assertAlmostEqual(inv.completed_goals[1]["exit_ratio"], 0.5)
        self.assertAlmostEqual(inv.runtime_state.remaining_ratio, 0.0)

    def test_protect_loss_after_take_profit_action(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {
                            "ratio": 0.1,
                            "exit_ratio": 0.5,
                            "actions": ["set_protect_loss"],
                        }
                    ]
                },
                "protect_loss": {"ratio": 0.0, "close_invest": True},
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        # 触及 10% 止盈半仓 + 激活 protect
        self.assertTrue(_react(inv, _tick("20240104", o=10, h=11.5, low=10.5, c=11.2)))
        self.assertTrue(inv.runtime_state.protect_loss_active)
        self.assertEqual(len(inv.completed_goals), 1)
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        # 回落到成本价 → protect_loss 清剩余
        self.assertFalse(_react(inv, _tick("20240105", o=10, h=10.2, low=9.8, c=10.0)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "protect_loss")
        self.assertEqual(len(inv.completed_goals), 2)

    def test_dynamic_loss_after_take_profit_action(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {
                            "ratio": 0.1,
                            "exit_ratio": 0.5,
                            "actions": ["set_dynamic_loss"],
                        }
                    ]
                },
                "dynamic_loss": {"ratio": -0.1, "close_invest": True},
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        # 止盈半仓，peak≈11.5
        self.assertTrue(_react(inv, _tick("20240104", o=10, h=11.5, low=10.5, c=11.2)))
        self.assertTrue(inv.runtime_state.dynamic_loss_active)
        # 从 peak 回撤 ≥10%：peak 至少 11.5，close 10.3 → -10.4%
        self.assertFalse(_react(inv, _tick("20240105", o=11, h=11.2, low=10.0, c=10.3)))
        self.assertEqual(inv.exit_info.reason, "dynamic_loss")

    def test_multi_stage_stop_loss_ordered(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "stop_loss": {
                    "stages": [
                        {"ratio": -0.1, "exit_ratio": 0.5},
                        {"ratio": -0.2, "close_invest": True},
                    ]
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("take_profit", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        # low=8 同时低于 -10% 与 -20%；同 tick 先触发第一档再第二档
        self.assertFalse(_react(inv, _tick("20240104", o=9, h=9.5, low=8.0, c=8.5)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(len(inv.completed_goals), 2)
        self.assertEqual(inv.completed_goals[0]["reason"], "stop_loss")
        self.assertAlmostEqual(inv.completed_goals[0]["exit_ratio"], 0.5)

    def test_settle_period_end_reason(self) -> None:
        """换仓清仓应标 period_end，默认 settle 仍为 simulate_end。"""
        from core.modules.strategy.core.engines.shared.data_class.investment import (
            ExitReason,
        )

        settings = _settings(simulation={"enter_price": "close", "exit_price": "close"})
        settings.apply_defaults()
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        self.assertTrue(_react(inv, _tick("20240102", o=10, h=11, low=9, c=10)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertFalse(
            inv.settle(*_tick("20240103", o=10, h=11, low=9, c=11), reason=ExitReason.PERIOD_END.value)
        )
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(inv.exit_info.reason, "period_end")

        inv2 = _inv(opp, settings)
        self.assertTrue(_react(inv2, _tick("20240102", o=10, h=11, low=9, c=10)))
        self.assertFalse(inv2.settle(*_tick("20240103", o=10, h=11, low=9, c=11)))
        self.assertEqual(inv2.exit_info.reason, "simulate_end")


class _CustomTakeProfitHooks(StrategyHooks):
    def __init__(self, *, trigger_keys: set[str]) -> None:
        self._trigger_keys = trigger_keys
        self.calls: list[str] = []

    def is_opportunity(self, ctx: StrategyContext, records) -> bool:
        _ = (ctx, records)
        return True

    def is_take_profit(self, ctx: StrategyContext, records, *, custom: str, stage: Any) -> bool:
        _ = (ctx, records, stage)
        self.calls.append(custom)
        return custom in self._trigger_keys


class _DefaultHooks(StrategyHooks):
    def is_opportunity(self, ctx: StrategyContext, records) -> bool:
        _ = (ctx, records)
        return True


class TestInvestmentCustomGoalHooks(unittest.TestCase):
    def test_custom_take_profit_triggers_via_hook(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [{"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"}],
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        hooks = _CustomTakeProfitHooks(trigger_keys={"bb_upper"})
        runtime = StrategyHookRuntime(hooks, strategy_name="demo", settings=settings)

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, hook_runtime=runtime)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=11, low=9.8, c=11.0)))
        self.assertEqual(inv.exit_info.reason, "take_profit")
        self.assertEqual(hooks.calls, ["bb_upper"])
        self.assertIn("take_profit:0:bb_upper", inv.runtime_state.triggered_take_profit_ids)

    def test_custom_false_does_not_trigger(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [{"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"}],
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        hooks = _CustomTakeProfitHooks(trigger_keys=set())
        runtime = StrategyHookRuntime(hooks, strategy_name="demo", settings=settings)
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, hook_runtime=runtime)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        self.assertTrue(_react(inv, _tick("20240104", o=10, h=12, low=10, c=11.5)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertEqual(inv.runtime_state.triggered_take_profit_ids, [])

    def test_missing_hook_runtime_raises(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [{"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"}],
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        with self.assertRaises(RuntimeError):
            inv.check_targets("20240103", _bar("20240103", o=10, h=11, low=9, c=10.5))

    def test_missing_hook_override_raises(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [{"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"}],
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        runtime = StrategyHookRuntime(_DefaultHooks(), strategy_name="demo", settings=settings)
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, hook_runtime=runtime)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        with self.assertRaises(RuntimeError):
            inv.check_targets("20240103", _bar("20240103", o=10, h=11, low=9, c=10.5))

    def test_mixed_ratio_and_custom_independent_trigger(self) -> None:
        """custom 段可独立触发，不要求前面的 ratio 段先触发。"""
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {"ratio": 0.2, "exit_ratio": 0.5},
                        {"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"},
                    ]
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        hooks = _CustomTakeProfitHooks(trigger_keys={"bb_upper"})
        runtime = StrategyHookRuntime(hooks, strategy_name="demo", settings=settings)
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, hook_runtime=runtime)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        # high=11.5 未达 20% 目标 12，但 custom hook 返回 True
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=11.5, low=10, c=11.2)))
        self.assertEqual(inv.exit_info.reason, "take_profit")
        self.assertEqual(len(inv.completed_goals), 1)
        self.assertEqual(inv.runtime_state.triggered_take_profit_ids, ["take_profit:1:bb_upper"])
        self.assertNotIn("take_profit:0:win20%", inv.runtime_state.triggered_take_profit_ids)

    def test_custom_same_bar_chain(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {"custom": "first", "exit_ratio": 0.5, "description": "第一段自定义止盈"},
                        {"custom": "second", "close_invest": True, "description": "第二段自定义止盈"},
                    ]
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        hooks = _CustomTakeProfitHooks(trigger_keys={"first", "second"})
        runtime = StrategyHookRuntime(hooks, strategy_name="demo", settings=settings)
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings, hook_runtime=runtime)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=12, low=10, c=11.5)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertEqual(len(inv.completed_goals), 2)
        self.assertAlmostEqual(inv.completed_goals[0]["exit_ratio"], 0.5)
        self.assertAlmostEqual(inv.completed_goals[1]["exit_ratio"], 0.5)
        self.assertEqual(hooks.calls, ["first", "second"])

    def test_exit_ratio_zero_action_only_no_position_change(self) -> None:
        """exit_ratio=0：只跑 actions，不卖出、不挂 pending exit。"""
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {
                            "ratio": 0.1,
                            "exit_ratio": 0,
                            "actions": ["set_protect_loss"],
                        }
                    ]
                },
                "protect_loss": {"ratio": 0, "close_invest": True},
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        self.assertTrue(_react(inv, _tick("20240104", o=10, h=11.5, low=10.5, c=11.2)))
        self.assertEqual(inv.lifecycle, Lifecycle.OPEN)
        self.assertIsNone(inv.pending_exit)
        self.assertEqual(len(inv.completed_goals), 0)
        self.assertAlmostEqual(inv.runtime_state.remaining_ratio, 1.0)
        self.assertTrue(inv.runtime_state.protect_loss_active)
        self.assertFalse(_react(inv, _tick("20240105", o=10, h=10.2, low=9.8, c=10.0)))
        self.assertEqual(inv.exit_info.reason, "protect_loss")

    def test_exit_ratio_zero_same_bar_chain_to_close(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "take_profit": {
                    "stages": [
                        {"ratio": 0.05, "exit_ratio": 0, "actions": ["set_protect_loss"]},
                        {"ratio": 0.2, "close_invest": True},
                    ]
                },
                "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
            },
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()

        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        _react(inv, _tick("20240103", o=10, h=11, low=9, c=10.5))
        # high=12.5 同时过 5% 与 20%；先 action-only，再同 tick 清仓
        self.assertFalse(_react(inv, _tick("20240104", o=10, h=12.5, low=10, c=12)))
        self.assertEqual(inv.lifecycle, Lifecycle.COMPLETE)
        self.assertTrue(inv.runtime_state.protect_loss_active)
        self.assertEqual(len(inv.completed_goals), 1)
        self.assertAlmostEqual(inv.completed_goals[0]["exit_ratio"], 1.0)


class TestLevelExit(unittest.TestCase):
    def _entered(self, settings: StrategySettings) -> Investment:
        opp = Opportunity(
            stock=StockInfo(id="600000.SH"),
            record_of_today=_bar("20240102", o=10, h=11, low=9, c=10),
            trigger_date="20240102",
            trigger_price=10.0,
        )
        inv = _inv(opp, settings)
        _react(inv, _tick("20240102", o=10, h=11, low=9, c=10))
        self.assertEqual(inv.entry.price_hfq, 10.0)
        return inv

    def test_stop_fills_at_level_when_close_recovers(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={"stop_loss": {"stages": [{"ratio": -0.1, "close_invest": True}]}},
        )
        settings.raw_settings["goal"].pop("take_profit", None)
        settings.apply_defaults()
        inv = self._entered(settings)
        self.assertFalse(
            _react(inv, _tick("20240103", o=9.5, h=10.2, low=8.5, c=9.8))
        )
        self.assertEqual(inv.exit_info.reason, "stop_loss")
        self.assertAlmostEqual(inv.exit_info.price_hfq, 9.0)
        self.assertAlmostEqual(inv.outcome.weighted_roi, -0.1)

    def test_stop_fills_at_open_when_gapped_through(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={"stop_loss": {"stages": [{"ratio": -0.1, "close_invest": True}]}},
        )
        settings.raw_settings["goal"].pop("take_profit", None)
        settings.apply_defaults()
        inv = self._entered(settings)
        self.assertFalse(
            _react(inv, _tick("20240103", o=8.5, h=9.2, low=8.2, c=9.0))
        )
        self.assertAlmostEqual(inv.exit_info.price_hfq, 8.5)
        self.assertAlmostEqual(inv.exit_info.price, 8.5)

    def test_take_profit_fills_at_level_when_close_gives_back(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={"take_profit": {"stages": [{"ratio": 0.1, "close_invest": True}]}},
        )
        settings.raw_settings["goal"].pop("stop_loss", None)
        settings.apply_defaults()
        inv = self._entered(settings)
        self.assertFalse(
            _react(inv, _tick("20240103", o=10.2, h=11.8, low=10.0, c=10.4))
        )
        self.assertEqual(inv.exit_info.reason, "take_profit")
        self.assertAlmostEqual(inv.exit_info.price_hfq, 11.0)
        self.assertAlmostEqual(inv.outcome.weighted_roi, 0.1)

    def test_same_bar_both_sides_stops_first(self) -> None:
        settings = _settings(
            simulation={"enter_price": "close", "exit_price": "close"},
            goal={
                "stop_loss": {"stages": [{"ratio": -0.1, "close_invest": True}]},
                "take_profit": {"stages": [{"ratio": 0.1, "close_invest": True}]},
            },
        )
        settings.apply_defaults()
        inv = self._entered(settings)
        self.assertFalse(
            _react(inv, _tick("20240103", o=10.0, h=12.0, low=8.0, c=10.5))
        )
        self.assertEqual(inv.exit_info.reason, "stop_loss")
        self.assertAlmostEqual(inv.exit_info.price_hfq, 9.0)


if __name__ == "__main__":
    unittest.main()
