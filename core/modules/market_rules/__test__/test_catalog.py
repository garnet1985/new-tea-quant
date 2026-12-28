"""市场规则目录与佣金覆盖。"""

from core.infra.locale import Locale
from core.infra.project_context.core.path_manager import PathManager
from core.modules.market_rules.core.catalog import (
    describe_market,
    list_market_catalog,
    save_commission_override,
)


def _use_lang(tmp_path, monkeypatch, lang: str) -> None:
    prefs = tmp_path / "locale.json"
    monkeypatch.setattr("core.infra.locale.core.prefs.prefs_path", lambda: prefs)
    Locale.reload()
    Locale.set_lang(lang)


def test_catalog_puts_china_hk_us_first() -> None:
    ids = [row["market_id"] for row in list_market_catalog()]
    assert ids[:3] == ["china_a_stock", "hong_kong", "us_stock"]


def test_china_catalog_shows_chinext_periods(tmp_path, monkeypatch) -> None:
    _use_lang(tmp_path, monkeypatch, "zh_hans")
    doc = describe_market("china_a_stock")
    by_key = {row["key"]: row for row in doc["amplitude"]["rules"]}
    assert by_key["chuang_ye_ban_before"]["period_label"] == "至 2020-08-23"
    assert by_key["chuang_ye_ban_before"]["ratio_label"] == "±10%"
    assert "ST ±5%" in by_key["chuang_ye_ban_before"]["risk_label"]
    assert by_key["chuang_ye_ban"]["period_label"] == "2020-08-24 起"
    assert doc["amplitude"]["default_label"] == "±10%"


def test_catalog_copy_follows_english(tmp_path, monkeypatch) -> None:
    _use_lang(tmp_path, monkeypatch, "en")
    doc = describe_market("china_a_stock")
    assert doc["name"] == "China A-shares"
    assert doc["description"].startswith("Shanghai, Shenzhen, and Beijing")
    by_key = {row["key"]: row for row in doc["amplitude"]["rules"]}
    assert by_key["chuang_ye_ban_before"]["period_label"] == "Until 2020-08-23"
    assert by_key["chuang_ye_ban"]["period_label"] == "From 2020-08-24"
    assert by_key["ke_chuang_ban"]["description"].startswith("STAR Market")
    fees = {row["key"]: row for row in doc["fees"]}
    assert fees["stamp_duty"]["side_label"] == "Sell"
    assert fees["stamp_duty"]["description"].startswith("Stamp duty")
    assert "No daily limit" == describe_market("us_stock")["amplitude"]["default_label"]


def test_save_commission_override_merges_userspace(tmp_path, monkeypatch) -> None:
    _use_lang(tmp_path, monkeypatch, "zh_hans")
    monkeypatch.setattr(PathManager, "get_user_config_root", lambda: tmp_path)
    doc = save_commission_override("us_stock", rate=0.0001, min_amount=1)
    commission = next(row for row in doc["fees"] if row["key"] == "commission")
    assert commission["rate"] == 0.0001
    assert commission["min_amount"] == 1
    assert commission["editable"] is True
    saved = (tmp_path / "markets" / "us_stock.json").read_text(encoding="utf-8")
    assert "0.0001" in saved
    # 幅度仍来自 core，没有被用户文件整份覆盖掉
    assert doc["amplitude"]["default_label"] == "无涨跌幅"
