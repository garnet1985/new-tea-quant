"""护栏：userspace 假契约 + 5m，证明取数不绑内置 DATA_KEY。

链路：settings 校验 → 时间轴 → base_time_field 轴类型 → PIT → 成交回放。
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

import pytest

pytestmark = pytest.mark.force_run

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.data_contract.core.base.base_key_contract import BaseContract
from core.modules.data_contract.core.data_contracts.stock_intraday_kline.issued import (
    StockIntradayKlineIssued,
)
from core.modules.data_contract.core.data_contracts.data_keys import SYS_DATA_KEY
from core.modules.market_rules import MarketRules
from core.modules.strategy.core.engines.price_factor.executor import (
    PriceFactorJobExecutor,
)
from core.modules.strategy.core.engines.shared.enum_result_contract import EnumResult
from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
from core.modules.strategy.core.engines.shared.services.strategy_settings import (
    StrategySettings,
)
from core.modules.strategy.core.helpers.kline_contract import (
    base_data_key_from_settings,
    is_calendar_kline_data_key,
    load_kline_rows,
)
from core.modules.strategy.core.helpers.run_timeline import (
    is_known_bar_interval,
    resolve_run_timeline,
)

_FAKE_KEY = "user.guard.kline.5m"
# 故意以 .daily 结尾：若靠后缀猜会误判成日历轴
_FAKE_MISLEADING_KEY = "user.guard.foo.daily"

_FAKE_BARS: List[Dict[str, Any]] = [
    {
        "bar_time": "202501020935",
        "date": "20250102",
        "open": 10.0,
        "high": 10.2,
        "low": 9.9,
        "close": 10.1,
        "volume": 1000,
        "raw": {"open": 10.0, "high": 10.2, "low": 9.9, "close": 10.1},
        "hfq": {"open": 10.0, "high": 10.2, "low": 9.9, "close": 10.1},
        "adj_factor": 1.0,
    },
    {
        "bar_time": "202501020940",
        "date": "20250102",
        "open": 10.1,
        "high": 10.3,
        "low": 10.0,
        "close": 10.2,
        "volume": 1100,
        "raw": {"open": 10.1, "high": 10.3, "low": 10.0, "close": 10.2},
        "hfq": {"open": 10.1, "high": 10.3, "low": 10.0, "close": 10.2},
        "adj_factor": 1.0,
    },
    {
        "bar_time": "202501020945",
        "date": "20250102",
        "open": 10.2,
        "high": 10.4,
        "low": 10.1,
        "close": 10.3,
        "volume": 1200,
        "raw": {"open": 10.2, "high": 10.4, "low": 10.1, "close": 10.3},
        "hfq": {"open": 10.2, "high": 10.4, "low": 10.1, "close": 10.3},
        "adj_factor": 1.0,
    },
]


class _Fake5mContract(BaseContract):
    """内存假加载器：不碰系统表 / 内置 key。"""

    def load(self, params: Mapping[str, Any]) -> List[Dict[str, Any]]:
        return list(_FAKE_BARS)

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, List[Dict[str, Any]]]:
        ids = [str(x).strip() for x in entity_ids if str(x).strip()]
        return {sid: list(_FAKE_BARS) for sid in ids}


def _decl(key: str) -> Dict[str, Any]:
    return {
        "meta": {
            "key": key,
            "type": "time_series",
            "scope": "per_entity",
            "list_data_key": SYS_DATA_KEY.STOCK_LIST,
            "display_name": "guardrail fake 5m",
            "unique_keys": ["bar_time"],
            "entity_keys": ["id"],
            "base_time_field": "bar_time",
            "contract": _Fake5mContract,
            "issued_class": StockIntradayKlineIssued,
        },
        "specific": {},
        "_is_customized": True,
    }


@pytest.fixture
def fake_user_contracts():
    prev_discovered = ContractIssuer._discovered
    prev_cache = dict(ContractIssuer._declarations_cache)
    try:
        if not ContractIssuer._discovered:
            ContractIssuer._auto_discover()
        cache = dict(ContractIssuer._declarations_cache)
        cache[_FAKE_KEY] = _decl(_FAKE_KEY)
        cache[_FAKE_MISLEADING_KEY] = _decl(_FAKE_MISLEADING_KEY)
        ContractIssuer._discovered = True
        ContractIssuer._declarations_cache = cache
        yield
    finally:
        ContractIssuer._discovered = prev_discovered
        ContractIssuer._declarations_cache = prev_cache


@pytest.fixture(autouse=True)
def _reset_mr():
    MarketRules.reset()
    yield
    MarketRules.reset()


def _settings() -> StrategySettings:
    return StrategySettings.from_dict(
        {
            "data": {"base": {"data_key": _FAKE_KEY}},
            "simulation": {
                "execution": {
                    "mode": "entity_based",
                    "bar_interval": "5m",
                    "start_date": "20250102",
                    "end_date": "20250102",
                }
            },
        }
    )


def test_axis_type_from_base_time_field_not_key_suffix(fake_user_contracts) -> None:
    assert not is_calendar_kline_data_key(_FAKE_KEY)
    # 后缀 .daily 不得盖过契约声明的 bar_time
    assert not is_calendar_kline_data_key(_FAKE_MISLEADING_KEY)
    assert is_calendar_kline_data_key(DATA_KEY.STOCK_KLINE_DAILY)


def test_settings_timeline_pit_replay_guardrail(
    fake_user_contracts, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert is_known_bar_interval("5m")
    settings = _settings()
    report = settings.validate()
    assert report.is_usable(), report.errors
    assert base_data_key_from_settings(settings) == _FAKE_KEY
    # 不得静默落到内置日 K
    assert base_data_key_from_settings(settings) != DATA_KEY.STOCK_KLINE_DAILY

    MarketRules.mount("china_a_stock")

    class _Cal:
        def load_open_dates(self, start, end, *, market=""):
            return ["20250102"]

    class _Svc:
        calendar = _Cal()

    class _DM:
        def __init__(self, *a, **k):
            self.service = _Svc()

    monkeypatch.setattr("core.modules.data_manager.DataManager", _DM)
    from core.modules.backtest_engine.contracts import Timeline

    monkeypatch.setattr(
        Timeline,
        "validate_window",
        classmethod(lambda cls, s, e: (s, e)),
    )

    tl = resolve_run_timeline(
        "20250102",
        "20250102",
        bar_interval="5m",
    )
    assert tl.kind == "clock"
    assert all(len(p) == 12 for p in tl.points)
    assert "202501020935" in tl.points

    sid = "600000.SH"
    rows = load_kline_rows(sid, data_key=_FAKE_KEY, start="20250102", end="20250102")
    assert len(rows) == 3
    assert rows[0]["bar_time"] == "202501020935"

    issued = ContractIssuer.issue(
        _FAKE_KEY,
        entity_ids=[sid],
        runtime={"entity_ids": [sid]},
        fill_in_data=True,
    )
    assert issued.get_base_time_field() == "bar_time"
    point = "202501020940"
    pit = issued.until(as_of=point)
    pit_rows = pit.get(sid) or []
    assert [r["bar_time"] for r in pit_rows] == ["202501020935", "202501020940"]
    AsOfSlice.base_bar(
        {_FAKE_KEY: pit_rows},
        base_data_key=_FAKE_KEY,
        as_of=point,
        min_required=1,
    )

    def _loader(stock_id: str, *, start_date: str, end_date: str, data_key: str = ""):
        assert data_key == _FAKE_KEY
        return list(_FAKE_BARS)

    inv = EnumResult(
        investment_id="1",
        trigger_date="202501020935",
        trigger_price=10.1,
        entry_date="202501020935",
        entry_price=10.1,
        entry_price_hfq=10.1,
        exit_date="202501020945",
        exit_price=10.3,
        exit_price_hfq=10.3,
        exit_reason="take_profit",
        lifecycle="complete",
        result="win",
        weighted_roi=0.02,
        holding_days=0,
    )
    out, _ = PriceFactorJobExecutor._replay_entity_investments(
        [inv],
        entity_id=sid,
        settings=settings,
        load_klines=_loader,
    )
    assert [r.opportunity_id for r in out] == ["1"]
