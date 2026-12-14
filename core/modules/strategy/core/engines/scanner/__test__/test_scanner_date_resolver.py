"""ScanDateResolver 单元测试。"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

from core.modules.strategy.core.engines.scanner.helpers.date_resolver import (
    ScanDateResolver,
)

pytestmark = pytest.mark.force_run


class _FakeCalendar:
    def __init__(self, *, strict: str = "", freshness: str = "") -> None:
        self._strict = strict
        self._freshness = freshness

    def get_real_world_latest_completed_trading_date(self) -> str:
        return self._strict


def _dm(*, strict: str = "20240110") -> Any:
    return SimpleNamespace(
        service=SimpleNamespace(calendar=_FakeCalendar(strict=strict)),
    )


def _patch_kline(
    monkeypatch: pytest.MonkeyPatch,
    *,
    latest: str,
    rows: List[Dict[str, Any]],
) -> None:
    def _latest(term: str = "daily", as_of: str = "") -> str:
        cap = str(as_of or "").strip()
        if cap and latest > cap:
            return ""
        return latest

    monkeypatch.setattr(
        "core.modules.strategy.core.engines.scanner.helpers.date_resolver._contract_kline_latest_date",
        _latest,
    )
    monkeypatch.setattr(
        "core.modules.strategy.core.engines.scanner.helpers.date_resolver.stock_ids_with_kline_on",
        lambda date, term="daily": sorted(
            {
                str(r.get("id") or "").strip()
                for r in rows
                if str(r.get("id") or "").strip()
            }
        ),
    )


def test_resolve_strict_scan_date(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_kline(
        monkeypatch,
        latest="20240110",
        rows=[{"id": "600000.SH"}, {"id": "000001.SZ"}],
    )
    resolver = ScanDateResolver(_dm(strict="20240110"))
    day, ids, meta = resolver.resolve_scan_date_with_meta(use_strict=True)
    assert day == "20240110"
    assert ids == ["000001.SZ", "600000.SH"]
    assert meta["mode"] == "strict"
    assert meta["use_strict"] is True
    assert "真实世界" in meta["source_detail"]


def test_anchor_clamps_to_kline_latest(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_kline(
        monkeypatch, latest="20240105", rows=[{"id": "600000.SH"}]
    )

    def _fake_freshness(_dm: Any) -> str:
        return "20240110"

    monkeypatch.setattr(
        "core.modules.data_source.DataSourceManager.resolve_freshness_end_date",
        _fake_freshness,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.config.get_assumed_latest_completed_trading_date",
        lambda: None,
    )
    meta = ScanDateResolver.resolve_anchor_meta(
        _dm(strict="20240110"), use_strict=False
    )
    assert meta["scan_date"] == "20240105"
    assert meta["source"] == "kline_latest"
    assert meta["mode"] == "non_strict"


def test_resolve_raises_when_no_stocks(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_kline(monkeypatch, latest="20240110", rows=[])
    resolver = ScanDateResolver(_dm(strict="20240110"))
    with pytest.raises(ValueError, match="no kline"):
        resolver.resolve_scan_date(use_strict=True)


class _CoverageCalendar(_FakeCalendar):
    def __init__(self, *, covered: str, opens: List[str], prev: str) -> None:
        super().__init__(strict="20240110")
        self._covered = covered
        self._opens = opens
        self._prev = prev

    def get_db_latest_trading_date(self) -> str:
        return self._covered

    def load_open_dates(self, start: str, end: str) -> List[str]:
        return [day for day in self._opens if start <= day <= end]

    def previous_open_date(self, before: str) -> str:
        return self._prev if self._prev < before else ""


def _patch_counts(monkeypatch: pytest.MonkeyPatch, counts: Dict[str, List[str]]) -> None:
    monkeypatch.setattr(
        "core.modules.strategy.core.engines.scanner.helpers.date_resolver._contract_kline_latest_date",
        lambda term="daily": "20240110",
    )
    monkeypatch.setattr(
        "core.modules.strategy.core.engines.scanner.helpers.date_resolver.stock_ids_with_kline_on",
        lambda date, term="daily": list(counts.get(date, [])),
    )


def test_strict_blocks_when_only_a_few_symbols_updated(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_counts(
        monkeypatch,
        {
            "20240110": ["600000.SH"],
            "20240109": [f"{i:06d}.SZ" for i in range(10)],
        },
    )
    dm = SimpleNamespace(
        service=SimpleNamespace(
            calendar=_CoverageCalendar(covered="20240110", opens=["20240110"], prev="20240109"),
        ),
    )
    reason = ScanDateResolver.strict_data_block_reason(dm)
    assert "只有 1 只" in reason
    assert "10 只" in reason


def test_strict_passes_when_universe_stays_close(monkeypatch: pytest.MonkeyPatch) -> None:
    symbols = [f"{i:06d}.SZ" for i in range(10)]
    _patch_counts(
        monkeypatch,
        {"20240110": symbols[:9], "20240109": symbols},
    )
    dm = SimpleNamespace(
        service=SimpleNamespace(
            calendar=_CoverageCalendar(covered="20240110", opens=["20240110"], prev="20240109"),
        ),
    )
    assert ScanDateResolver.strict_data_block_reason(dm) == ""


def test_strict_blocks_when_local_calendar_does_not_cover_the_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_counts(monkeypatch, {"20240110": ["600000.SH"]})
    dm = SimpleNamespace(
        service=SimpleNamespace(
            calendar=_CoverageCalendar(covered="20240109", opens=[], prev=""),
        ),
    )
    reason = ScanDateResolver.strict_data_block_reason(dm)
    assert "没有覆盖" in reason


def test_demo_does_not_pass_the_assumed_date(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_kline(monkeypatch, latest="20240110", rows=[{"id": "600000.SH"}])
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.config.get_assumed_latest_completed_trading_date",
        lambda: "20240105",
    )
    meta = ScanDateResolver.resolve_anchor_meta(_dm(), use_strict=False)
    assert meta["scan_date"] == ""
    assert meta["source"] == "data_json_assumed_latest"


def test_non_strict_meta_mentions_data_json(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_kline(
        monkeypatch, latest="20240110", rows=[{"id": "600000.SH"}]
    )

    def _fake_freshness(_dm: Any) -> str:
        return "20240110"

    monkeypatch.setattr(
        "core.modules.data_source.DataSourceManager.resolve_freshness_end_date",
        _fake_freshness,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.config.get_assumed_latest_completed_trading_date",
        lambda: "20240115",
    )
    meta = ScanDateResolver.resolve_anchor_meta(
        _dm(strict="20240110"), use_strict=False
    )
    assert meta["mode"] == "non_strict"
    assert meta["scan_date"] == "20240110"
    assert meta["source"] == "data_json_assumed_latest"
    assert "不超过假定截止日" in meta["source_detail"]
    assert "2024-01-15" in meta["source_detail"]
    assert meta["assumed_latest_completed_trading_date"] == "20240115"
