#!/usr/bin/env python3
"""GoalSettings 解析单元测试。"""

from __future__ import annotations

import unittest

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.engines.shared.services.strategy_settings import (
    StrategySettings,
)


class TestGoalSettings(unittest.TestCase):
    def test_parse_valid_goal(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "stop_loss": {
                        "stages": [
                            {"ratio": -0.2, "close_invest": True, "name": "loss20%"}
                        ]
                    },
                    "take_profit": {"stages": [{"ratio": 0.2, "close_invest": True}]},
                },
            }
        )
        goal = settings.goal
        self.assertIsNotNone(goal.stop_loss)
        self.assertIsNotNone(goal.take_profit)
        assert goal.stop_loss is not None
        assert goal.take_profit is not None
        self.assertEqual(goal.stop_loss.exit_ratio, 1.0)
        self.assertTrue(goal.stop_loss.close_invest)
        self.assertEqual(goal.take_profit.name, "win20%")
        self.assertEqual(goal.exit_price(goal.stop_loss, 10.0), 8.0)

    def test_rejects_missing_exit_spec(self) -> None:
        settings = StrategySettings(
            raw_settings={"goal": {"stop_loss": {"stages": [{"ratio": -0.2}]}}},
        )
        with self.assertRaises(ValueError):
            _ = settings.goal.stop_loss

    def test_partial_exit_ratio(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {"stages": [{"ratio": 0.1, "exit_ratio": 0.5}]},
                },
            }
        )
        stage = settings.goal.take_profit
        assert stage is not None
        self.assertEqual(stage.exit_ratio, 0.5)
        self.assertFalse(stage.close_invest)
        self.assertEqual(stage.name, "win10%")

    def test_multi_stage_take_profit_with_actions(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {
                                "ratio": 0.1,
                                "exit_ratio": 0.5,
                                "actions": ["set_protect_loss"],
                            },
                            {
                                "ratio": 0.2,
                                "close_invest": True,
                                "actions": ["set_dynamic_loss"],
                            },
                        ]
                    },
                    "protect_loss": {"ratio": 0, "close_invest": True},
                    "dynamic_loss": {"ratio": -0.1, "close_invest": True},
                },
            }
        )
        stages = settings.goal.take_profit_stages
        self.assertEqual(len(stages), 2)
        self.assertEqual(stages[0].actions, ("set_protect_loss",))
        self.assertEqual(stages[1].actions, ("set_dynamic_loss",))
        protect = settings.goal.protect_loss
        dynamic = settings.goal.dynamic_loss
        assert protect is not None and dynamic is not None
        self.assertEqual(protect.ratio, 0.0)
        self.assertEqual(dynamic.ratio, -0.1)
        report = settings.validate()
        self.assertTrue(report.is_valid)

    def test_partial_take_profit_with_protect_is_valid(self) -> None:
        """止盈不必盖满 1：半仓止盈 + protect_loss 收口是合法设计。"""
        settings = StrategySettings(
            raw_settings={
                "goal": {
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
                },
            }
        )
        report = settings.validate()
        self.assertTrue(report.is_valid)

    def test_partial_stages_plus_dynamic_is_valid(self) -> None:
        """10%→50%、20%→40%，剩余由 dynamic_loss 收口。"""
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {"ratio": 0.1, "exit_ratio": 0.5},
                            {"ratio": 0.2, "exit_ratio": 0.4},
                        ]
                    },
                    "dynamic_loss": {"ratio": -0.1, "close_invest": True},
                },
            }
        )
        report = settings.validate()
        self.assertTrue(report.is_valid)
        stages = settings.goal.take_profit_stages
        self.assertAlmostEqual(sum(s.exit_ratio for s in stages), 0.9)

    def test_two_absolute_half_stages_valid(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {"ratio": 0.1, "exit_ratio": 0.5},
                            {"ratio": 0.2, "exit_ratio": 0.5},
                        ]
                    }
                },
            }
        )
        report = settings.validate()
        self.assertTrue(report.is_valid)

    def test_rejects_bad_action(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {
                                "ratio": 0.1,
                                "close_invest": True,
                                "actions": ["set_something_else"],
                            }
                        ]
                    }
                },
            }
        )
        with self.assertRaises(ValueError):
            _ = settings.goal.take_profit_stages

    def test_validate_reports_bad_stop_loss(self) -> None:
        settings = StrategySettings(
            raw_settings={"goal": {"stop_loss": {"stages": [{"ratio": -0.2}]}}},
        )
        report = settings.validate()
        self.assertFalse(report.is_valid)

    def test_parse_custom_stage(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"},
                        ]
                    }
                },
            }
        )
        stage = settings.goal.take_profit
        assert stage is not None
        self.assertIsNone(stage.ratio)
        self.assertEqual(stage.custom, "bb_upper")
        self.assertEqual(stage.name, "bb_upper")
        self.assertEqual(stage.stage_id, "take_profit:0:bb_upper")
        self.assertEqual(stage.exit_ratio, 1.0)
        self.assertTrue(stage.close_invest)
        self.assertEqual(stage.description, "上破布林上轨")

    def test_rejects_custom_without_description(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [{"custom": "bb_upper", "close_invest": True}],
                    }
                },
            }
        )
        with self.assertRaises(ValueError):
            _ = settings.goal.take_profit_stages
        report = settings.validate()
        self.assertFalse(report.is_valid)

    def test_rejects_ratio_and_custom_both(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {"ratio": 0.1, "custom": "bb_upper", "close_invest": True},
                        ]
                    }
                },
            }
        )
        with self.assertRaises(ValueError):
            _ = settings.goal.take_profit_stages

    def test_custom_stage_keys(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "stop_loss": {
                        "stages": [{"custom": "atr_stop", "close_invest": True, "description": "ATR 止损"}]
                    },
                    "take_profit": {
                        "stages": [
                            {"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"},
                            {"custom": "atr_stop", "exit_ratio": 0.5, "description": "ATR 减仓"},
                        ]
                    },
                },
            }
        )
        self.assertEqual(settings.goal.custom_stage_keys(), ("atr_stop", "bb_upper"))

    def test_exit_price_raises_for_custom(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [{"custom": "bb_upper", "close_invest": True, "description": "上破布林上轨"}],
                    }
                },
            }
        )
        stage = settings.goal.take_profit
        assert stage is not None
        with self.assertRaises(ValueError):
            settings.goal.exit_price(stage, 10.0)

    def test_parse_exit_ratio_zero_action_only(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "take_profit": {
                        "stages": [
                            {
                                "custom": "bb_middle",
                                "description": "日内最高价触及布林中轨",
                                "exit_ratio": 0,
                                "actions": ["set_protect_loss"],
                            }
                        ]
                    }
                },
            }
        )
        stage = settings.goal.take_profit
        assert stage is not None
        self.assertEqual(stage.exit_ratio, 0.0)
        self.assertFalse(stage.close_invest)
        self.assertEqual(stage.actions, ("set_protect_loss",))
        report = settings.validate()
        self.assertTrue(report.is_valid)

    def test_stage_parse_is_cached_until_raw_changes(self) -> None:
        settings = StrategySettings(
            raw_settings={
                "goal": {
                    "stop_loss": {
                        "stages": [{"ratio": -0.2, "close_invest": True}],
                    },
                    "take_profit": {
                        "stages": [{"ratio": 0.2, "close_invest": True}],
                    },
                },
            }
        )
        goal = settings.goal
        first = goal.stop_loss_stages
        self.assertIs(goal.stop_loss_stages, first)
        self.assertIs(goal.stop_loss, first[0])

        goal.raw_settings["goal"]["stop_loss"]["stages"][0]["ratio"] = -0.1
        again = goal.stop_loss_stages
        self.assertIsNot(again, first)
        assert goal.stop_loss is not None
        self.assertEqual(goal.stop_loss.ratio, -0.1)

        goal.raw_settings["goal"].pop("take_profit")
        self.assertIsNone(goal.take_profit)


if __name__ == "__main__":
    unittest.main()
