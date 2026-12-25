"""MySQL JSON 缓存读出来是字符串时，load_json 仍返回对象。"""
from core.modules.data_manager.core.data_services.db_cache.db_cache_service import (
    DbCacheService,
    _json_object,
)


class _Model:
    def __init__(self, row):
        self.row = row

    def load_by_key(self, key):
        return self.row


def _service(row):
    svc = DbCacheService.__new__(DbCacheService)
    svc._cache_model = _Model(row)
    return svc


def test_json_object_parses_mysql_string():
    assert _json_object('{"synced_at": "20261216"}') == {"synced_at": "20261216"}
    assert _json_object({"synced_at": "20261216"}) == {"synced_at": "20261216"}
    assert _json_object(None) is None
    assert _json_object("not-json") is None


def test_load_json_returns_dict_when_driver_gives_string():
    svc = _service({"json": '{"date": "20261224"}'})
    assert svc.load_json("latest_completed_trading_date") == {"date": "20261224"}


def test_load_json_keeps_dict():
    svc = _service({"json": {"date": "20261224"}})
    assert svc.load("latest_completed_trading_date", field="json") == {"date": "20261224"}
