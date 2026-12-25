"""上次更新记在系统缓存里，状态按声明的步长判断。"""

from core.modules.data_source.core.service.renew_check import (
    cache_key,
    remember_checked,
    source_is_due,
)


class _Cache:
    def __init__(self):
        self.rows = {}

    def load_by_key(self, key):
        text = self.rows.get(key)
        if text is None:
            return None
        return {"key": key, "text": text}

    def save_by_key(self, key, text=None, json=None):
        self.rows[key] = text
        return 1


class _Table:
    def __init__(self, latest=None, *, field="date", has_last_update=False, calendar=""):
        self.latest = latest
        self.field = field
        self.has_last_update = has_last_update
        self.calendar = calendar

    def load_schema(self):
        fields = [{"name": self.field}]
        if self.has_last_update:
            fields.append({"name": "last_update"})
        return {"fields": fields}

    def load_one(self, condition="1=1", params=(), order_by=None):
        if self.latest is None:
            return None
        return {self.field: self.latest, "last_update": self.latest}

    def load_db_latest_completed_trading_date(self, as_of_date=None, market=None):
        return self.calendar


class _Manager:
    def __init__(self, cache, table):
        self.cache = cache
        self.table = table

    def get_table(self, name):
        if name == "sys_cache_kv":
            return self.cache
        return self.table


class _Config:
    def __init__(self, *, date_field="date", date_format="day", unit="day", length=1, table="sys_data_lpr"):
        self._date_field = date_field
        self._date_format = date_format
        self._unit = unit
        self._length = length
        self._table = table

    def get_update_every(self):
        return {"unit": self._unit, "length": self._length}

    def get_date_field(self):
        return self._date_field

    def get_date_format(self):
        return self._date_format

    def get_table_name(self):
        return self._table


class _Handler:
    def __init__(self, manager, *, dry_run=False, errors=0):
        self.context = {
            "data_manager": manager,
            "latest_completed_trading_date": "20261224",
            "is_dry_run": dry_run,
            "_bundle_error_count": errors,
        }

    def get_key(self):
        return "lpr"


def test_successful_renew_records_the_market_day():
    cache = _Cache()
    remember_checked(_Handler(_Manager(cache, _Table())))
    assert cache.rows[cache_key("lpr")] == "20261224"


def test_failed_bundles_do_not_record_a_checked_day():
    cache = _Cache()
    remember_checked(_Handler(_Manager(cache, _Table()), errors=1))
    assert cache.rows == {}


def test_empty_cache_is_seeded_from_the_latest_data_day():
    cache = _Cache()
    manager = _Manager(cache, _Table("20261030"))
    context = {
        "config": _Config(),
        "data_manager": manager,
        "latest_completed_trading_date": "20261224",
    }
    assert source_is_due(context, "lpr") is True
    assert cache.rows[cache_key("lpr")] == "20261030"


def test_seeded_current_month_stays_current():
    cache = _Cache()
    manager = _Manager(cache, _Table("202611", field="date"))
    context = {
        "config": _Config(date_format="month", unit="month", table="sys_data_cpi"),
        "data_manager": manager,
        "latest_completed_trading_date": "20261224",
    }
    assert source_is_due(context, "cpi") is False
    assert cache.rows[cache_key("cpi")] == "20261130"
