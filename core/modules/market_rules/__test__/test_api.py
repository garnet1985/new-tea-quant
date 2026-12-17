#!/usr/bin/env python3
"""Market Rules 公开 API 测试。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.modules.market_rules import MarketRules
from core.modules.market_rules.contracts import LotSizeResolved, MarketRuleset


@pytest.fixture(autouse=True)
def _reset_mount():
    MarketRules.reset()
    yield
    MarketRules.reset()


class TestMarketRulesFacade:
    def test_mount_current_and_a_stock_basics(self):
        rules = MarketRules.mount("china_a_stock")
        assert isinstance(rules, MarketRuleset)
        assert MarketRules.current() is rules
        assert MarketRules.market_id() == "china_a_stock"
        assert rules.calendar_market_id() == "SSE"
        assert rules.pnl_color_rule() == "red_up"
        assert rules.currency() == "CNY"
        assert not rules.is_allowed_to_sell(0)
        assert rules.is_allowed_to_sell(1)
        assert rules.get_limit_ratio() == 0.1
        assert rules.get_limit_ratio_for_stock("688001.SH") == 0.2
        assert rules.get_limit_ratio_for_stock("600000.SH", status_tags=["st"]) == 0.05
        # 昨收 10 → 涨停 11 / 跌停 9：一字 vs 普通贴板
        assert rules.is_one_word_limit_up(11.0, 11.0, 11.0, 11.0, 10.0, "600000.SH")
        assert not rules.is_one_word_limit_up(11.0, 11.0, 10.5, 11.0, 10.0, "600000.SH")
        assert rules.is_at_limit_up(11.0, 10.0, "600000.SH")
        assert rules.is_one_word_limit_down(9.0, 9.0, 9.0, 9.0, 10.0, "600000.SH")
        assert not rules.is_one_word_limit_down(9.8, 9.9, 9.0, 9.0, 10.0, "600000.SH")
        assert rules.is_at_limit_down(9.0, 10.0, "600000.SH")
        lot = rules.resolve_lot_size("688001.SH")
        assert isinstance(lot, LotSizeResolved)
        assert lot.min_lot == 200
        assert lot.lot_step == 1

    def test_a_share_limit_follows_effective_period(self):
        rules = MarketRules.mount("china_a_stock")
        # 创业板改革日 2020-08-24：此前 ±10% / ST ±5%，此后含 ST 均为 ±20%
        assert rules.get_limit_ratio_for_stock("300750.SZ", as_of_date="20200821") == 0.1
        assert (
            rules.get_limit_ratio_for_stock(
                "300750.SZ", status_tags=["st"], as_of_date="20200821"
            )
            == 0.05
        )
        assert rules.get_limit_ratio_for_stock("300750.SZ", as_of_date="20200824") == 0.2
        assert (
            rules.get_limit_ratio_for_stock(
                "300750.SZ", status_tags=["st"], as_of_date="20200824"
            )
            == 0.2
        )
        # 未传日期时用当前仍生效的规则
        assert rules.get_limit_ratio_for_stock("300750.SZ") == 0.2
        # 科创板开板日起 ±20%；北交所开市日起 ±30%，此前回到主板默认
        assert rules.get_limit_ratio_for_stock("688001.SH", as_of_date="20190722") == 0.2
        assert rules.get_limit_ratio_for_stock("830001.BJ", as_of_date="20211114") == 0.1
        assert rules.get_limit_ratio_for_stock("830001.BJ", as_of_date="20211115") == 0.3
        assert rules.get_limit_ratio_for_stock("600000.SH", as_of_date="20100104") == 0.1

    def test_us_and_hk(self):
        us = MarketRules.mount("us_stock")
        assert us.is_allowed_to_sell(0)
        assert us.get_limit_ratio() == 0.0
        assert us.get_min_lot() == 1
        assert us.pnl_color_rule() == "green_up"

        hk = MarketRules.mount("hong_kong")
        assert hk.calendar_market_id() == "HKEX"
        assert hk.allow_short() is True
        # 无 board_lot 数据时回退 default 100
        assert hk.resolve_lot_size("0700.HK").min_lot == 100

    def test_instrument_maps_lot_override_and_provider(self):
        rules = MarketRules.mount("hong_kong")
        # JSON overrides 优先
        assert rules.resolve_lot_size("0700.HK").min_lot == 100
        assert rules.resolve_lot_size("0005.HK").min_lot == 400
        # 注入 provider：模拟 stock.list.board_lot（无 override 的标的）
        MarketRules.set_lot_field_provider(
            lambda stock_id, field: 500 if stock_id == "9999.HK" else None
        )
        lot = rules.resolve_lot_size("9999.HK")
        assert lot.min_lot == 500
        assert lot.lot_step == 500
        assert lot.board_entry_key == "instrument_map"
        # 未命中 provider → default
        assert rules.resolve_lot_size("0001.HK").min_lot == 100

    def test_instrument_maps_lot_inline_overrides(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
        user_root = tmp_path / "userspace" / "system" / "config"
        markets = user_root / "markets"
        markets.mkdir(parents=True)
        (markets / "hong_kong.json").write_text(
            json.dumps(
                {
                    "instrument_maps": {
                        "lot": {
                            "source": "data",
                            "field": "board_lot",
                            "overrides": {"09988.HK": {"min_lot": 50, "lot_step": 50}},
                        }
                    }
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(
            "core.infra.project_context.core.path_manager.PathManager.get_user_config_root",
            lambda: user_root,
        )
        rules = MarketRules.mount("hong_kong")
        lot = rules.resolve_lot_size("09988.HK")
        assert lot.min_lot == 50
        assert lot.lot_step == 50

    def test_available_and_catalog(self):
        ids = MarketRules.available_ids()
        for mid in (
            "china_a_stock",
            "hong_kong",
            "japan_stock",
            "korea_stock",
            "us_stock",
            "australia_stock",
            "uk_stock",
            "germany_stock",
        ):
            assert mid in ids
        MarketRules.mount("us_stock")
        rows = MarketRules.list_catalog_entries()
        by_id = {r["market_id"]: r for r in rows}
        assert by_id["us_stock"]["mounted"] is True
        assert by_id["china_a_stock"]["mounted"] is False
        assert by_id["china_a_stock"]["source"] == "core"

    def test_new_region_stubs_mount(self):
        jp = MarketRules.mount("japan_stock")
        assert jp.calendar_market_id() == "TSE"
        assert jp.get_min_lot() == 100
        assert jp.pnl_color_rule() == "red_up"
        # 昨收 1000 落在 <1500 档（JPX 绝对价差示意 300）
        up, down = jp.compute_limit_prices(1000)
        assert up == 1300 and down == 700
        assert jp.tick_size(2500) == 1

        kr = MarketRules.mount("korea_stock")
        assert kr.calendar_market_id() == "KRX"
        assert kr.get_limit_ratio() == 0.3
        assert kr.get_limit_ratio_for_stock("005930.KS", as_of_date="20150612") == 0.15
        assert kr.get_limit_ratio_for_stock("005930.KS", as_of_date="20150615") == 0.3
        assert any(c["key"] == "securities_transaction_tax" for c in kr.fee_components())
        assert kr.tick_size(3000) == 5

        au = MarketRules.mount("australia_stock")
        assert au.calendar_market_id() == "ASX"
        assert au.currency() == "AUD"
        assert au.min_notional() == 500
        assert au.is_notional_sufficient(10, 40) is False
        assert au.is_notional_sufficient(10, 50) is True

        uk = MarketRules.mount("uk_stock")
        assert uk.calendar_market_id() == "LSE"
        stamp = next(c for c in uk.fee_components() if c["key"] == "stamp_duty_sdrt")
        assert stamp["side"] == "buy"

        de = MarketRules.mount("germany_stock")
        assert de.calendar_market_id() == "XETR"
        assert de.currency() == "EUR"

    def test_layer2_tick_tradable_ipo_demo(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
        hk = MarketRules.mount("hong_kong")
        assert hk.tick_size(15) == 0.02
        assert hk.resolve_lot_size("0005.HK").min_lot == 400
        assert hk.settlement_t_plus() == 2

        user_root = tmp_path / "userspace" / "system" / "config"
        markets = user_root / "markets"
        markets.mkdir(parents=True)
        (markets / "china_a_stock.json").write_text(
            json.dumps(
                {
                    "risk_tags": [
                        {
                            "id": "ipo_no_limit",
                            "matching": {
                                "match_on": "data_period",
                                "data_key": "stock.ipo_no_limit_periods",
                            },
                            "demo_periods": {
                                "688001.SH": [["20240102", "20240110"]]
                            },
                            "rules": [{"type": "amplitude", "ratio": 0}],
                        },
                        {
                            "id": "trading_halt",
                            "matching": {
                                "match_on": "data_period",
                                "data_key": "stock.halt_periods",
                            },
                            "demo_periods": {
                                "600000.SH": [["20240105", "20240105"]]
                            },
                            "rules": [
                                {
                                    "type": "tradable",
                                    "allow_enter": False,
                                    "allow_exit": False,
                                }
                            ],
                        },
                    ]
                }
            ),
            encoding="utf-8",
        )
        (markets / "hong_kong.json").write_text(
            json.dumps(
                {
                    "risk_tags": [
                        {
                            "id": "trading_halt",
                            "matching": {
                                "match_on": "data_period",
                                "data_key": "stock.halt_periods",
                            },
                            "demo_periods": {
                                "0700.HK": [["20240108", "20240109"]]
                            },
                            "rules": [
                                {
                                    "type": "tradable",
                                    "allow_enter": False,
                                    "allow_exit": False,
                                }
                            ],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(
            "core.infra.project_context.core.path_manager.PathManager.get_user_config_root",
            lambda: user_root,
        )

        hk = MarketRules.mount("hong_kong")
        assert hk.is_tradable("0700.HK", "20240108") is False
        assert hk.is_tradable("0700.HK", "20240110") is True

        cn = MarketRules.mount("china_a_stock")
        assert cn.tick_size(10) == 0.01
        assert cn.get_limit_ratio_for_stock("688001.SH", as_of_date="20240105") == 0.0
        assert cn.get_limit_ratio_for_stock("688001.SH", as_of_date="20240120") == 0.2
        assert cn.is_tradable("600000.SH", "20240105") is False
        assert cn.is_tradable("600000.SH", "20240106") is True

    def test_default_market_id(self):
        assert MarketRules.default_market_id() == "china_a_stock"

    def test_current_without_mount_raises(self):
        with pytest.raises(RuntimeError):
            MarketRules.current()

    def test_for_market_does_not_switch_current(self):
        MarketRules.mount("china_a_stock")
        other = MarketRules.for_market("us_stock")
        assert other.market_id == "us_stock"
        assert MarketRules.market_id() == "china_a_stock"

    def test_fee_components_shape(self):
        rules = MarketRules.mount("china_a_stock")
        comps = rules.fee_components()
        keys = {c["key"] for c in comps}
        assert "commission" in keys
        assert "stamp_duty" in keys
        stamp = next(c for c in comps if c["key"] == "stamp_duty")
        assert stamp["side"] == "sell"
        assert float(stamp["rate"]) == 0.0005

    def test_userspace_override(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
        user_root = tmp_path / "userspace" / "system" / "config"
        markets = user_root / "markets"
        markets.mkdir(parents=True)
        (markets / "china_a_stock.json").write_text(
            json.dumps(
                {
                    "meta": {"trading_days_per_year": 250},
                    "trading": {"allow_short": True},
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(
            "core.infra.project_context.core.path_manager.PathManager.get_user_config_root",
            lambda: user_root,
        )
        rules = MarketRules.mount("china_a_stock")
        assert rules.trading_days_per_year() == 250
        assert rules.allow_short() is True
        assert rules.get_limit_ratio() == 0.1

    def test_userspace_only_market(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
        user_root = tmp_path / "userspace" / "system" / "config"
        markets = user_root / "markets"
        markets.mkdir(parents=True)
        (markets / "demo_custom.json").write_text(
            json.dumps(
                {
                    "market_id": "demo_custom",
                    "meta": {
                        "name": "Demo",
                        "currency": "USD",
                        "calendar": "NYSE",
                        "pnl_color_rule": "green_up",
                        "trading_days_per_year": 252,
                    },
                    "trading": {"sell_restriction_t_plus": 0, "allow_short": False},
                    "amplitude_limit": {"default_ratio": 0.0, "price_round_decimals": 2},
                    "lot_size": {"default_min_lot": 1, "default_lot_step": 1},
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(
            "core.infra.project_context.core.path_manager.PathManager.get_user_config_root",
            lambda: user_root,
        )
        assert "demo_custom" in MarketRules.available_ids()
        rules = MarketRules.mount("demo_custom")
        assert rules.name == "Demo"
        row = next(r for r in MarketRules.list_catalog_entries() if r["market_id"] == "demo_custom")
        assert row["source"] == "userspace"


class TestAutoInjectDerivation:
    """auto_inject_contract_keys 由 risk_tags data_period 推导。"""

    def test_china_derives_st_and_halt(self):
        rules = MarketRules.mount("china_a_stock")
        inject = rules.auto_inject_contract_keys()
        assert "stock.st_periods" in inject
        assert "stock.halt_periods" in inject
        # 虚拟 IPO key 不注入 contract
        assert "stock.ipo_no_limit_periods" not in inject

    def test_hk_derives_halt_only(self):
        rules = MarketRules.mount("hong_kong")
        inject = rules.auto_inject_contract_keys()
        assert "stock.halt_periods" in inject
        assert "stock.st_periods" not in inject

    def test_all_markets_cover_halt(self):
        for market_id in MarketRules.available_ids():
            inject = MarketRules.mount(market_id).auto_inject_contract_keys()
            assert "stock.halt_periods" in inject, market_id
