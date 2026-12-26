"""K 线按周期算缺口，再收成每股一次官网请求。"""

from core.modules.data_source.contracts import DataSourceConfig
from core.modules.ntq_external.core.data_source.handlers.stock_klines.handler import (
    StockKlinesHooks,
    union_term_windows,
)
from core.modules.ntq_external.core.data_source.handlers.stock_klines.settings import settings


def test_settings_group_by_id_and_term():
    config = DataSourceConfig.from_dict(settings, "stock_klines")
    assert config.get_group_fields() == ["id", "term"]
    assert config.get_group_by_terms() == ["daily", "weekly", "monthly"]
    assert config.get_group_by_key() is None


def test_union_keeps_the_earliest_lagging_term():
    windows = union_term_windows({
        "000001.SZ::daily": ("20260101", "20261224"),
        "000001.SZ::weekly": ("20261219", "20261224"),
        "000001.SZ::monthly": ("20261225", "20261224"),
        "000002.SZ::daily": ("20261225", "20261224"),
        "000002.SZ::weekly": ("20261219", "20261224"),
    })
    assert windows == {
        "000001.SZ": ("20260101", "20261224"),
        "000002.SZ": ("20261219", "20261224"),
    }


class _FakeHandler:
    def __init__(self, config, stocks):
        self.context = {
            "config": config,
            "stock_list": stocks,
        }
        self._config = config

    def get_key(self):
        return "stock_klines"

    def _get_entity_list(self):
        return list(self.context["stock_list"])

    def _extract_entity_id(self, entity_info, entity_key_field, context):
        _ = context
        if isinstance(entity_info, dict):
            return entity_info.get(entity_key_field)
        return entity_info

    def _build_job(self, entity_info, apis_conf, date_range):
        from core.modules.data_source.core.base_class.base_handler import BaseHandler

        handler = BaseHandler.__new__(BaseHandler)
        handler.context = self.context
        handler.hooks = self.hooks
        handler.get_key = self.get_key
        handler._extract_entity_id = self._extract_entity_id
        return BaseHandler._build_job(handler, entity_info, apis_conf, date_range)


def test_handler_rebuilds_one_job_per_stock_with_union_window():
    config = DataSourceConfig.from_dict(settings, "stock_klines")
    hooks = StockKlinesHooks()
    fake = _FakeHandler(config, [{"id": "000001.SZ"}, {"id": "000002.SZ"}])
    fake.hooks = hooks
    hooks.bind(fake)
    jobs = hooks.on_after_build_jobs(
        fake.context,
        [],
        {
            "000001.SZ::daily": ("20260101", "20261224"),
            "000001.SZ::weekly": ("20261219", "20261224"),
            "000001.SZ::monthly": ("20261216", "20261224"),
            "000002.SZ::daily": ("20261225", "20261224"),
            "000002.SZ::monthly": ("20261216", "20261224"),
        },
    )
    assert len(jobs) == 2
    by_id = {job.apis[0].params.get("id"): job for job in jobs}
    assert by_id["000001.SZ"].start_date == "20260101"
    assert by_id["000001.SZ"].end_date == "20261224"
    assert by_id["000002.SZ"].start_date == "20261216"
    assert by_id["000002.SZ"].end_date == "20261224"
