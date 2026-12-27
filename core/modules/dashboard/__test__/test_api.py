"""公开 Facade 冒烟。"""

from __future__ import annotations

import pytest

from core.modules.dashboard import Dashboard
from core.modules.dashboard.core.indicators import normalize_indicator_keys
from core.modules.dashboard.core.periods import list_periods
from core.modules.dashboard.core.stocks import market_code_from_id, market_label

pytestmark = pytest.mark.force_run


def test_facade_exports() -> None:
    assert Dashboard.MAX_INDICATORS == 5
    assert callable(Dashboard.list_stocks)
    assert callable(Dashboard.load_chart)
    assert callable(Dashboard.load_finance)
    catalog = Dashboard.indicator_catalog()
    assert [row["key"] for row in catalog] == [
        "ma",
        "ema",
        "boll",
        "macd",
        "rsi",
        "kdj",
        "atr",
        "obv",
    ]


def test_normalize_rejects_unknown_and_overflow() -> None:
    with pytest.raises(ValueError, match="不支持的指标"):
        normalize_indicator_keys(["nope"])
    with pytest.raises(ValueError, match="最多"):
        normalize_indicator_keys(["ma", "ema", "boll", "macd", "rsi", "kdj"])
    assert normalize_indicator_keys(["MA", "ma", "rsi"]) == ["ma", "rsi"]


def test_list_periods_always_includes_dwm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "core.modules.dashboard.core.periods._catalog_kline_keys",
        lambda: [
            {"term": "daily", "data_key": "stock.kline.daily", "label": "日K"},
            {"term": "1h", "data_key": "stock.kline.1h", "label": "1小时"},
        ],
    )
    monkeypatch.setattr(
        "core.modules.dashboard.core.periods.load_kline_rows",
        lambda stock_id, data_key: [{"date": "20240102"}] if data_key.endswith("1h") else [],
    )
    rows = list_periods("000001.SZ")
    assert [row["term"] for row in rows] == ["daily", "weekly", "monthly", "1h"]


def test_list_stocks_include_delisted(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeList:
        def load_listed(self):
            return [{"id": "000001.SZ", "name": "平安银行", "list_status": "L"}]

        def load_delisted(self):
            return [{"id": "000003.SZ", "name": "已退市", "list_status": "D"}]

        def industry_name_map(self, ids):
            return {}

    class FakeStock:
        list = FakeList()

    class FakeDM:
        stock = FakeStock()

        def get_table(self, name):
            return None

    monkeypatch.setattr(
        "core.modules.dashboard.core.stocks.DataManager",
        lambda: FakeDM(),
    )
    monkeypatch.setattr(
        "core.modules.dashboard.core.stocks._daily_cutoff_map",
        lambda: {},
    )
    listed = Dashboard.list_stocks()
    assert [row["id"] for row in listed] == ["000001.SZ"]
    assert listed[0]["list_status"] == "L"
    assert listed[0]["board"] == ""
    both = Dashboard.list_stocks(include_delisted=True)
    assert [row["id"] for row in both] == ["000001.SZ", "000003.SZ"]
    assert both[1]["list_status"] == "D"


def test_load_finance_sorts_quarters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.find_stock",
        lambda stock_id: {"id": "000001.SZ", "name": "平安银行"},
    )
    monkeypatch.setattr(
        "core.modules.dashboard.core.finance.load_finance_rows",
        lambda stock_id: [
            {"quarter": "2024Q4", "ann_date": "20250315", "eps": 2.1, "roe": 10.5},
            {"quarter": "2024Q2", "ann_date": "20240820", "eps": 1.2, "roe": None},
            {"quarter": "", "eps": 9},
        ],
    )
    payload = Dashboard.load_finance("000001.SZ")
    assert payload["stock_id"] == "000001.SZ"
    assert [row["quarter"] for row in payload["reports"]] == ["2024Q2", "2024Q4"]
    assert payload["reports"][1]["values"]["eps"] == 2.1
    assert payload["reports"][0]["values"]["roe"] is None
    assert payload["fields"][0]["key"] == "eps"
    assert payload["fields"][0]["group"] == "per_share"


def test_load_chart_includes_finance_events_and_daily_metrics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.find_stock",
        lambda stock_id: {"id": "000001.SZ", "name": "平安银行"},
    )
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.list_periods",
        lambda stock_id: [{"term": "daily", "data_key": "stock.kline.daily", "label": "日K"}],
    )
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.load_kline_rows",
        lambda stock_id, data_key: [
            {
                "date": "20240816",
                "open": 10,
                "close": 11,
                "high": 11.2,
                "low": 9.8,
                "volume": 1000,
            },
            {
                "date": "20240819",
                "open": 11,
                "close": 10.5,
                "high": 11.1,
                "low": 10.4,
                "volume": 900,
            },
        ],
    )
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.compute_indicator_series",
        lambda rows, keys: [],
    )
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.list_reports",
        lambda stock_id: [
            {
                "quarter": "2024Q2",
                "ann_date": "20240817",
                "values": {
                    "eps": 1.2,
                    "roe": 10.0,
                    "netprofit_yoy": 5.0,
                    "debt_to_assets": 90.0,
                },
            },
            {"quarter": "2024Q1", "ann_date": "", "values": {"eps": 0.5}},
        ],
    )
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.list_daily_metrics",
        lambda stock_id: [
            {
                "date": "20240816",
                "pe_ttm": 5.1,
                "pb": 0.5,
                "turnover_rate": 0.4,
                "volume_ratio": 0.8,
                "total_market_value": 1000.0,
            }
        ],
    )
    payload = Dashboard.load_chart("000001.SZ")
    assert [row["quarter"] for row in payload["finance_events"]] == ["2024Q2"]
    assert payload["finance_events"][0]["date"] == "20240817"
    assert payload["finance_events"][0]["snapshot"]["eps"] == 1.2
    assert payload["daily_metrics"][0]["pe_ttm"] == 5.1
    assert payload["candles"][0]["date"] == "20240816"


def test_load_finance_unknown_stock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "core.modules.dashboard.dashboard.find_stock",
        lambda stock_id: None,
    )
    with pytest.raises(ValueError, match="未找到股票"):
        Dashboard.load_finance("NOPE")


def test_market_code_and_label() -> None:
    assert market_code_from_id("000001.SZ") == "SZ"
    assert market_code_from_id("600000.SH") == "SH"
    assert market_code_from_id("430047.BJ") == "BJ"
    assert market_code_from_id("000001") == ""
    assert market_label("SZ") == "深市"
    assert market_label("SH") == "沪市"
    assert market_label("BJ") == "北交所"
