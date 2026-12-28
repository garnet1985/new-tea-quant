"""has_base_data：有日 K 才算有基础数据。"""

from core.infra.project_context import ProjectContext


def test_has_base_data_follows_daily_kline(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.strategy.core.helpers.kline_contract.load_kline_latest_date",
        lambda term="daily", as_of="": "20240110" if not as_of else "",
    )
    assert ProjectContext.has_base_data() is True


def test_has_base_data_is_false_without_daily_kline(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.strategy.core.helpers.kline_contract.load_kline_latest_date",
        lambda term="daily", as_of="": "",
    )
    assert ProjectContext.has_base_data() is False


def test_has_base_data_is_false_when_unreadable(monkeypatch) -> None:
    def _boom(term="daily", as_of=""):
        raise RuntimeError("db locked")

    monkeypatch.setattr(
        "core.modules.strategy.core.helpers.kline_contract.load_kline_latest_date",
        _boom,
    )
    assert ProjectContext.has_base_data() is False
