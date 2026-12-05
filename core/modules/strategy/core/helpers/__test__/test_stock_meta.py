"""StockMetaHelper：ProcessPool suspend 期间不得打开主库；行读走 ContractIssuer。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from core.modules.strategy.core.helpers.stock_meta import StockMetaHelper

pytestmark = pytest.mark.force_run


def test_load_returns_fallback_when_pool_suspended() -> None:
    with patch.object(StockMetaHelper, "_duckdb_pool_suspended", return_value=True):
        with patch(
            "core.modules.strategy.core.helpers.stock_meta.ContractIssuer.issue",
            side_effect=AssertionError("must not issue contract while suspended"),
        ):
            out = StockMetaHelper.load("600000.SH")
    assert out["id"] == "600000.SH"
    assert out["name"] == "600000.SH"


def test_load_map_skips_db_when_pool_suspended() -> None:
    with patch.object(StockMetaHelper, "_duckdb_pool_suspended", return_value=True):
        with patch(
            "core.modules.strategy.core.helpers.stock_meta.ContractIssuer.issue",
            side_effect=AssertionError("must not issue contract while suspended"),
        ):
            out = StockMetaHelper.load_map(["a", "b"])
    assert set(out) == {"a", "b"}
    assert out["a"]["id"] == "a"


def test_from_payload_prefers_cached_stock_info() -> None:
    with patch.object(
        StockMetaHelper,
        "load_map",
        side_effect=AssertionError("must use payload cache"),
    ):
        out = StockMetaHelper.from_payload(
            {
                "stock_info": {
                    "600000.SH": {
                        "id": "600000.SH",
                        "name": "浦发银行",
                        "delist_date": "",
                    }
                }
            },
            ["600000.SH"],
        )
    assert out["600000.SH"]["name"] == "浦发银行"


def test_load_map_uses_stock_list_contract_once() -> None:
    list_contract = MagicMock()
    list_contract.is_loaded = True
    list_contract.get_data.return_value = [
        {
            "id": "600000.SH",
            "name": "浦发银行",
            "delist_date": "0",
            "type": "股票",
            "exchange_center": "SSE",
            "list_status": "L",
            "list_date": "19991110",
        }
    ]
    sw_contract = MagicMock()
    sw_contract.is_loaded = True
    sw_contract.get_data.return_value = {
        "600000.SH": [{"l1_name": "银行"}],
    }

    def _issue(key, **kwargs):
        if key == "stock.list":
            return list_contract
        if key == "stock.sw_industry":
            return sw_contract
        raise AssertionError(f"unexpected key {key}")

    with patch.object(StockMetaHelper, "_duckdb_pool_suspended", return_value=False):
        with patch(
            "core.modules.strategy.core.helpers.stock_meta.ContractIssuer.issue",
            side_effect=_issue,
        ) as issue:
            out = StockMetaHelper.load_map(["600000.SH", "missing"])

    list_calls = [c for c in issue.call_args_list if c.args and c.args[0] == "stock.list"]
    assert len(list_calls) == 1
    assert out["600000.SH"]["name"] == "浦发银行"
    assert out["600000.SH"]["delist_date"] == ""
    assert out["600000.SH"]["industry"] == "银行"
    assert out["missing"]["name"] == "missing"


def test_load_issues_stock_list_with_stock_id() -> None:
    list_contract = MagicMock()
    list_contract.is_loaded = True
    list_contract.get_data.return_value = [
        {
            "id": "600000.SH",
            "name": "浦发银行",
            "list_status": "L",
            "list_date": "19991110",
            "delist_date": "",
        }
    ]
    sw_contract = MagicMock()
    sw_contract.is_loaded = True
    sw_contract.get_data.return_value = {"600000.SH": [{"l1_name": "银行"}]}

    def _issue(key, **kwargs):
        if key == "stock.list":
            assert kwargs.get("runtime") == {"stock_id": "600000.SH"}
            return list_contract
        if key == "stock.sw_industry":
            return sw_contract
        raise AssertionError(f"unexpected key {key}")

    with patch.object(StockMetaHelper, "_duckdb_pool_suspended", return_value=False):
        with patch(
            "core.modules.strategy.core.helpers.stock_meta.ContractIssuer.issue",
            side_effect=_issue,
        ):
            out = StockMetaHelper.load("600000.SH")

    assert out["name"] == "浦发银行"
    assert out["industry"] == "银行"
