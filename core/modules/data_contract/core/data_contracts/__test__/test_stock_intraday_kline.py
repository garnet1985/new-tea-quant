"""stock.kline.1h：issued until（bar_time）与 contract 窗界（表可空）。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, List
from unittest.mock import patch

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.data_contract.core.data_contracts.stock_intraday_kline.contract import (
    StockIntradayKlineContract,
)
from core.modules.data_contract.core.data_contracts.stock_intraday_kline.issued import (
    StockIntradayKlineIssued,
)


def test_data_key_constant() -> None:
    assert DATA_KEY.STOCK_KLINE_1H == "stock.kline.1h"


def test_key_discovered() -> None:
    keys = ContractIssuer.get_all_keys()
    assert DATA_KEY.STOCK_KLINE_1H in keys


def test_issue_uses_intraday_issued_class() -> None:
    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_1H,
        fill_in_data=False,
    )
    assert isinstance(c, StockIntradayKlineIssued)
    assert c.normalize_as_of("202501020930") == "202501020930"
    assert c.normalize_as_of("20250102") == "202501022359"


def test_until_tolerates_empty_table() -> None:
    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_1H,
        entity_ids=["600000.SH"],
        runtime={"term": "1h", "start": "20250101", "end": "20250131"},
        fill_in_data=True,
    )
    pit = c.until(as_of="202501021500")
    assert isinstance(pit, dict)
    assert pit.get("600000.SH") == [] or pit.get("600000.SH") is not None


def test_load_calls_intraday_table() -> None:
    captured: Dict[str, Any] = {}

    class FakeModel:
        def load_range(self, stock_id: str, *, term: str, start: str, end: str) -> List[Dict]:
            captured["stock_id"] = stock_id
            captured["term"] = term
            captured["start"] = start
            captured["end"] = end
            return []

    with patch.object(
        StockIntradayKlineContract,
        "_model",
        return_value=FakeModel(),
    ):
        rows = StockIntradayKlineContract().load(
            {
                "entity_id": "600000.SH",
                "term": "1h",
                "start": "20250102",
                "end": "20250103",
            }
        )
    assert rows == []
    assert captured["stock_id"] == "600000.SH"
    assert captured["term"] == "1h"
