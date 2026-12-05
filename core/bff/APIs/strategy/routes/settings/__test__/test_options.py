"""Tests for strategy settings option catalogs (V2-04)."""

from __future__ import annotations

from core.bff.APIs.strategy.routes.settings.options import StrategySettingsOptions
from core.infra.locale import Locale
from core.modules.strategy.contracts import AssumptionTemplate


def _locale_zh_hans(tmp_path, monkeypatch):
    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("zh_hans")


def test_portfolio_allocation_modes(tmp_path, monkeypatch):
    _locale_zh_hans(tmp_path, monkeypatch)
    items = StrategySettingsOptions.items_portfolio()
    values = {row["value"] for row in items}
    assert values == {"equal_capital", "equal_shares", "kelly", "custom"}
    assert all("label" in row for row in items)
    by_value = {row["value"]: row for row in items}
    assert by_value["equal_capital"]["label"] == "等额资金"
    assert "tooltip" in by_value["equal_capital"]


def test_sampling_strategies_include_weighted(tmp_path, monkeypatch):
    _locale_zh_hans(tmp_path, monkeypatch)
    items = StrategySettingsOptions.items_sampling()
    values = {row["value"] for row in items}
    assert "weighted" in values
    assert "uniform" in values
    by_value = {row["value"]: row for row in items}
    assert by_value["weighted"]["label"] == "加权采样"


def test_risk_control_tags(tmp_path, monkeypatch):
    _locale_zh_hans(tmp_path, monkeypatch)
    items = StrategySettingsOptions.items_risk_control()
    values = {row["value"] for row in items}
    assert values == {"st", "star_st"}
    by_value = {row["value"]: row for row in items}
    assert by_value["st"]["label"] == "ST"


def test_simulation_template_defaults_are_nested_tradability(tmp_path, monkeypatch):
    _locale_zh_hans(tmp_path, monkeypatch)
    items = StrategySettingsOptions.items_simulation()
    by_value = {row["value"]: row for row in items}
    assert "none" not in by_value
    assert AssumptionTemplate.NAMED.issubset(by_value.keys())
    assert "custom" in by_value
    assert by_value["standard"]["label"] == "标准"

    standard = by_value["standard"]["defaults"]
    assert "tradability" in standard
    assert standard["tradability"]["enter_price"] == "touch"
    assert "buy_price_model" not in standard
    assert "skip_investment_when" not in standard

    custom = by_value["custom"]["defaults"]
    assert custom == {}


def test_market_rules_non_empty(tmp_path, monkeypatch):
    _locale_zh_hans(tmp_path, monkeypatch)

    items = StrategySettingsOptions.items_market_rules()
    assert len(items) >= 1
    by_value = {row["value"]: row for row in items}
    assert "china_a_stock" in by_value
    assert by_value["china_a_stock"]["label"] != "china_a_stock"
    assert "australia_stock" in by_value
    assert by_value["australia_stock"]["label"] != "australia_stock"
    assert "澳" in by_value["australia_stock"]["label"] or "Australia" in by_value[
        "australia_stock"
    ]["label"]
