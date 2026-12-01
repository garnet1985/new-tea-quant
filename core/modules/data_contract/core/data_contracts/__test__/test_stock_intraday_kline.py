"""stock.kline.8h：issued until（bar_time）与 contract 窗界。"""

from __future__ import annotations

from unittest.mock import patch

import pytest

pytestmark = pytest.mark.force_run

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.data_contract.core.data_contracts.stock_intraday_kline.contract import (
    StockIntradayKlineContract,
    _norm_bar_bound,
)
from core.modules.data_contract.core.data_contracts.stock_intraday_kline.issued import (
    StockIntradayKlineIssued,
)


def test_norm_bar_bound_day_and_stamp() -> None:
    assert _norm_bar_bound("20250102", end=False) == "202501020000"
    assert _norm_bar_bound("20250102", end=True) == "202501022359"
    assert _norm_bar_bound("202501020930") == "202501020930"
    assert _norm_bar_bound("2025-01-02 09:30") == "202501020930"


def test_data_key_registered() -> None:
    assert DATA_KEY.STOCK_KLINE_8H == "stock.kline.8h"
    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}
    issuer = ContractIssuer()
    issuer.discover()
    keys = issuer.list_available_keys()
    assert DATA_KEY.STOCK_KLINE_8H in keys


def test_issue_uses_intraday_issued_class() -> None:
    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}
    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_8H,
        entity_ids=["600000.SH"],
        fill_in_data=False,
    )
    assert isinstance(c, StockIntradayKlineIssued)
    assert c.get_base_time_field() == "bar_time"
    assert c.normalize_as_of("202501020930") == "202501020930"
    assert c.normalize_as_of("20250102") == "202501022359"


def test_until_keeps_bars_through_stamp() -> None:
    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}
    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_8H,
        entity_ids=["600000.SH"],
        fill_in_data=False,
    )
    c.data = {
        "600000.SH": [
            {"bar_time": "202501020930", "close": 1.0},
            {"bar_time": "202501021500", "close": 2.0},
            {"bar_time": "202501030930", "close": 3.0},
        ]
    }
    c.is_loaded = True
    pit = c.until(as_of="202501021500")
    rows = pit["600000.SH"]
    assert [r["close"] for r in rows] == [1.0, 2.0]
    pit2 = c.until(as_of="202501030930")
    assert [r["close"] for r in pit2["600000.SH"]] == [1.0, 2.0, 3.0]


def test_load_calls_intraday_table() -> None:
    loader = StockIntradayKlineContract()
    with patch.object(
        StockIntradayKlineContract,
        "_model",
    ) as model_cls:
        model = model_cls.return_value
        model.load_range.return_value = [
            {
                "bar_time": "202501020930",
                "open": 9.0,
                "high": 11.0,
                "low": 8.5,
                "close": 10.0,
                "pre_close": 9.5,
            }
        ]
        rows = loader.load(
            {
                "entity_id": "600000.SH",
                "term": "8h",
                "start": "20250101",
                "end": "20250131",
            }
        )
    model.load_range.assert_called_once_with(
        "600000.SH",
        term="8h",
        start="202501010000",
        end="202501312359",
    )
    bar = rows[0]
    assert bar["close"] == 10.0
    assert isinstance(bar.get("raw"), dict) and bar["raw"]["close"] == 10.0
    assert isinstance(bar.get("hfq"), dict) and bar["hfq"]["close"] == 10.0
    assert bar.get("adj_factor") == 1.0
