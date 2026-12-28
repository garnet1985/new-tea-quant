"""官网同步会在翻页前打出进度，并且只拉这一张表的计划区间。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run


def test_pull_prints_the_page_it_is_waiting_on(capsys, monkeypatch):
    from core.modules.data_source.core.progress import SyncProgress
    from core.modules.data_source.core.service import official_sync

    class _Provider:
        def __init__(self):
            self.calls = []

        def sync(self, table, start=None, end=None):
            self.calls.append((table, start, end))
            if len(self.calls) == 1:
                return {"rows": [{"date": "20230101"}], "next_start": "c.2", "total": 4}
            return {"rows": [{"date": "20230102"}], "next_start": None}

    class _Handler:
        def get_key(self):
            return "cpi"

        def __init__(self):
            self.progress = SyncProgress("cpi")
            self.context = {
                "providers": {"ntq": _Provider()},
                "is_dry_run": False,
            }

    handler = _Handler()
    official_sync._upsert = lambda handler, table, rows: None
    saved = official_sync._pull(handler, "sys_data_cpi", "20230101", "20251231")
    text = capsys.readouterr().out
    assert saved == 2
    assert handler.context["providers"]["ntq"].calls[0] == (
        "sys_data_cpi",
        "20230101",
        "20251231",
    )
    assert "正在读取第 1 页，已写入 0 行" in text
    assert "正在读取第 2 页，已写入 1 行，25%" in text


class _Job:
    def __init__(self, entity_id, start, end):
        self.start_date = start
        self.end_date = end
        self.apis = [type("Api", (), {"params": {"id": entity_id}})()]


class _EntityProvider:
    def __init__(self, plan):
        self.plan_result = plan
        self.synced = []
        self.asked = None

    def plan_entities(self, table, stocks, pack):
        self.asked = (table, stocks, pack)
        return self.plan_result

    def sync(self, table, start=None, end=None, entity_id=None):
        self.synced.append((entity_id, start, end))
        return {"rows": [{"id": entity_id, "date": start}], "next_start": None}

    def sync_batch(self, table, ids, start=None, end=None):
        self.synced.append((list(ids), start, end))
        return {
            "rows": [{"id": item, "date": start} for item in ids],
            "next_start": None,
            "settled_through": end,
        }


def _entity_handler(provider):
    from core.modules.data_source.core.progress import SyncProgress

    class _Config:
        def get_table_name(self):
            return "sys_data_stock_klines"

    handler = type("Handler", (), {})()
    handler.get_key = lambda: "stock_klines"
    handler.progress = SyncProgress("stock_klines")
    handler.context = {
        "providers": {"ntq": provider},
        "config": _Config(),
        "is_dry_run": False,
    }
    return handler


def test_entities_in_one_window_share_a_batch(capsys, monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    provider = _EntityProvider({
        "files": [],
        "stocks": [
            {"id": "000001.SZ", "start": "20260101", "end": "20261014"},
            {"id": "000002.SZ", "start": "20260101", "end": "20261014"},
        ],
    })
    handler = _entity_handler(provider)
    jobs = [
        _Job("000001.SZ", "20260101", "20261014"),
        _Job("000002.SZ", "20260101", "20261014"),
    ]
    saved = official_sync.pull_entities(handler, jobs)
    text = capsys.readouterr().out
    assert saved == 2
    assert provider.synced == [
        (["000001.SZ", "000002.SZ"], "20260101", "20261014"),
    ]
    assert "抓取 1/1，已写入 2 行" in text
    assert "远端计划没有数据包，改为按批拉取" in text


def test_plan_imports_the_cache_and_keeps_the_early_stock(capsys, monkeypatch):
    from core.modules.data_source.core.service import official_sync

    imported = []

    def fake_import(handler, provider, table, path, ids, start, end):
        imported.append((path, list(ids), start, end))
        return 9

    monkeypatch.setattr(official_sync, "_import_snapshot", fake_import)
    provider = _EntityProvider({
        "files": [
            {
                "path": "/api/v1/ntq-data/pack/sys_data_stock_klines",
                "from": "20100101",
                "through": "20101231",
                "ids": ["000003.SZ"],
            },
            {
                "path": "/api/recent.csv.gz",
                "from": "20260920",
                "through": "20261014",
                "ids": ["000001.SZ"],
            },
        ],
        "stocks": [],
    })
    handler = _entity_handler(provider)
    jobs = [
        _Job("000001.SZ", "20261001", "20261014"),
        _Job("000003.SZ", "20100101", "20261014"),
    ]
    saved = official_sync.pull_entities(handler, jobs)
    text = capsys.readouterr().out
    assert saved == 18
    assert "远端计划：2 个数据包" in text
    assert imported[0][1] == ["000003.SZ"]
    assert imported[1][1] == ["000001.SZ"]
    assert provider.synced == []
    assert provider.asked[1][0]["id"] == "000003.SZ"
    assert provider.asked[1][0]["start"] == "20100101"


def test_plan_imports_the_early_gap_before_the_cache(capsys, monkeypatch):
    from core.modules.data_source.core.service import official_sync
    from core.modules.data_source.core.service import renew_progress

    imported = []
    settled = []

    def fake_import(handler, provider, table, path, ids, start, end):
        imported.append((path, list(ids), start, end))
        return 3

    monkeypatch.setattr(official_sync, "_import_snapshot", fake_import)
    monkeypatch.setattr(
        renew_progress,
        "remember_settled",
        lambda handler, entity_id, settled_through: settled.append((entity_id, settled_through)),
    )
    provider = _EntityProvider({
        "files": [
            {
                "path": "/api/v1/ntq-data/cache/renew/all/sys_data_stock_klines",
                "from": "20261216",
                "through": "20261224",
                "ids": ["000001.SZ"],
            },
            {
                "path": "/api/v1/ntq-data/pack/sys_data_stock_klines",
                "from": "20261201",
                "through": "20261215",
                "ids": ["000001.SZ"],
            },
        ],
        "stocks": [],
    })
    handler = _entity_handler(provider)
    saved = official_sync.pull_entities(
        handler,
        [_Job("000001.SZ", "20261201", "20261224")],
    )
    text = capsys.readouterr().out
    assert saved == 6
    assert "远端计划：2 个数据包" in text
    assert imported[0][2:] == ("20261201", "20261215")
    assert imported[1][2:] == ("20261216", "20261224")
    assert settled == [("000001.SZ", "20261224")]


def test_pack_progress_does_not_finish_before_batches(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    ticks = []
    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    monkeypatch.setattr(official_sync, "_import_snapshot", lambda *args, **kwargs: 9)
    monkeypatch.setattr(
        official_sync,
        "tick_renew_leaf",
        lambda done, total, **_kwargs: ticks.append((done, total)),
    )
    provider = _EntityProvider({
        "files": [
            {
                "path": "/api/v1/ntq-data/pack/sys_data_stock_klines",
                "from": "20100101",
                "through": "20101231",
                "ids": ["000003.SZ"],
            },
            {
                "path": "/api/recent.csv.gz",
                "from": "20260920",
                "through": "20261014",
                "ids": ["000001.SZ"],
            },
        ],
        "stocks": [],
    })
    handler = _entity_handler(provider)
    official_sync.pull_entities(handler, [
        _Job("000001.SZ", "20261001", "20261014"),
        _Job("000003.SZ", "20100101", "20261014"),
    ])
    assert ticks == [(1, 2), (2, 2)]


def test_busy_slot_is_waited_out_past_a_handful_of_retries(monkeypatch):
    import io
    import json
    import urllib.error

    from core.modules.ntq_external.core.data_source.providers.ntq import (
        provider as ntq_provider,
    )
    from core.modules.ntq_external.core.data_source.providers.ntq.provider import NtqProvider

    calls = {"n": 0}

    def urlopen_https(request, timeout=None, **_kwargs):
        calls["n"] += 1
        calls["timeout"] = timeout
        if calls["n"] <= 7:
            raise urllib.error.HTTPError(
                request.full_url,
                429,
                "busy",
                {"Retry-After": "2"},
                io.BytesIO(b"{}"),
            )
        body = json.dumps({
            "table": "sys_data_stock_klines",
            "id": "000001.SZ",
            "rows": [{"id": "000001.SZ"}],
        }).encode()
        response = io.BytesIO(body)
        response.status = 200
        response.headers = {}
        return response

    monkeypatch.setattr(ntq_provider, "urlopen_https", urlopen_https)
    monkeypatch.setattr(ntq_provider.time, "sleep", lambda pause: None)
    provider = NtqProvider({"token": "t", "base_url": "https://example.test"})
    page = provider.sync("sys_data_stock_klines", entity_id="000001.SZ")
    assert page["rows"] == [{"id": "000001.SZ"}]
    assert calls["n"] == 8
    assert calls["timeout"] == 120.0


def test_closed_chunks_meet_on_the_next_day():
    from core.modules.data_source.core.service.official_sync import _closed_chunks

    assert _closed_chunks("20200101", "20221231") == [
        ("20200101", "20201231"),
        ("20210101", "20211231"),
        ("20220101", "20221231"),
    ]
    leap = _closed_chunks("20240229", "20250301")
    assert leap[0] == ("20240229", "20250227")
    assert leap[1][0] == "20250228"
    quarters = _closed_chunks("2020Q1", "2021Q2")
    assert quarters == [("2020Q1", "2020Q4"), ("2021Q1", "2021Q2")]


def test_nearby_starts_share_one_batch(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    provider = _EntityProvider({
        "files": [],
        "stocks": [
            {"id": "000001.SZ", "start": "20260101", "end": "20260131"},
            {"id": "000002.SZ", "start": "20260103", "end": "20260131"},
            {"id": "000002.SZ", "start": "20260210", "end": "20260220"},
        ],
    })
    handler = _entity_handler(provider)
    jobs = [
        _Job("000001.SZ", "20260101", "20260131"),
        _Job("000002.SZ", "20260103", "20260131"),
        _Job("000002.SZ", "20260210", "20260220"),
    ]
    saved = official_sync.pull_entities(handler, jobs)
    assert saved == 3
    assert provider.synced == [
        (["000001.SZ", "000002.SZ"], "20260101", "20260131"),
        (["000002.SZ"], "20260210", "20260220"),
    ]


def test_distant_start_does_not_drag_the_batch(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    provider = _EntityProvider({
        "files": [],
        "batch_ids": 500,
        "stocks": [
            {"id": "000001.SZ", "start": "20080201", "end": "20261215"},
            {"id": "000002.SZ", "start": "20261031", "end": "20261215"},
        ],
    })
    handler = _entity_handler(provider)
    official_sync.pull_entities(handler, [
        _Job("000001.SZ", "20080201", "20261215"),
        _Job("000002.SZ", "20261031", "20261215"),
    ])
    assert provider.synced[0][0] == ["000001.SZ"]
    assert provider.synced[0][1] == "20080201"
    assert provider.synced[-1] == (["000002.SZ"], "20261031", "20261215")
    assert all(call[0] != ["000001.SZ", "000002.SZ"] for call in provider.synced)


def test_plan_batch_limit_and_span_are_used(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    ids = [f"{index:06d}.SZ" for index in range(1001)]
    provider = _EntityProvider({
        "files": [],
        "batch_ids": 1000,
        "batch_days": 1102,
        "stocks": [
            {"id": item, "start": "20231225", "end": "20261224"} for item in ids
        ],
    })
    handler = _entity_handler(provider)
    saved = official_sync.pull_entities(
        handler,
        [_Job(item, "20231225", "20261224") for item in ids],
    )
    assert saved == 3003
    assert len(provider.synced[0][0]) == 100
    assert provider.synced[0][1] == "20231225"


def test_one_hundred_and_one_stocks_take_two_batches(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    ids = [f"{index:06d}.SZ" for index in range(101)]
    provider = _EntityProvider({
        "files": [],
        "stocks": [
            {"id": item, "start": "20260101", "end": "20260131"} for item in ids
        ],
    })
    handler = _entity_handler(provider)
    saved = official_sync.pull_entities(handler, [_Job(item, "20260101", "20260131") for item in ids])
    assert saved == 101
    assert len(provider.synced) == 2
    assert len(provider.synced[0][0]) == 100
    assert provider.synced[1][0] == [ids[-1]]


def test_http_500_splits_the_batch_and_writes_both_halves(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    written = []
    monkeypatch.setattr(
        official_sync,
        "_upsert",
        lambda handler, table, rows: written.append([row["id"] for row in rows]),
    )
    provider = _EntityProvider({
        "files": [],
        "batch_ids": 4,
        "stocks": [
            {"id": "000001.SZ", "start": "20260101", "end": "20260131"},
            {"id": "000002.SZ", "start": "20260101", "end": "20260131"},
            {"id": "000003.SZ", "start": "20260101", "end": "20260131"},
            {"id": "000004.SZ", "start": "20260101", "end": "20260131"},
        ],
    })

    def sync_batch(table, ids, start=None, end=None):
        provider.synced.append((list(ids), start, end))
        if len(ids) > 2:
            from core.modules.data_source.core.data_class.error import ProviderError
            raise ProviderError("ntq", "sync", RuntimeError("HTTP 500"))
        return {
            "rows": [{"id": item, "date": start} for item in ids],
            "next_start": None,
            "settled_through": end,
        }

    provider.sync_batch = sync_batch
    handler = _entity_handler(provider)
    saved = official_sync.pull_entities(
        handler,
        [_Job(item, "20260101", "20260131") for item in (
            "000001.SZ", "000002.SZ", "000003.SZ", "000004.SZ",
        )],
    )
    assert saved == 4
    assert provider.synced[0][0] == ["000001.SZ", "000002.SZ", "000003.SZ", "000004.SZ"]
    assert written == [["000001.SZ", "000002.SZ"], ["000003.SZ", "000004.SZ"]]


def test_failed_batch_does_not_write(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    written = []
    monkeypatch.setattr(
        official_sync,
        "_upsert",
        lambda handler, table, rows: written.append(rows),
    )
    provider = _EntityProvider({"files": [], "stocks": [{"id": "000001.SZ", "start": "20260101", "end": "20260131"}]})

    def fail(table, ids, start=None, end=None):
        raise RuntimeError("down")

    provider.sync_batch = fail
    handler = _entity_handler(provider)
    try:
        official_sync.pull_entities(handler, [_Job("000001.SZ", "20260101", "20260131")])
    except RuntimeError as exc:
        assert str(exc) == "down"
    else:
        raise AssertionError("batch failure should surface")
    assert written == []


def test_quarter_jobs_send_quarter_dates(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    provider = _EntityProvider({
        "files": [],
        "batch_ids": 1000,
        "batch_quarters": 4,
        "stocks": [
            {"id": "000001.SZ", "start": "2026Q4", "end": "2026Q4"},
            {"id": "000002.SZ", "start": "20230701", "end": "2025Q3"},
        ],
    })
    handler = _entity_handler(provider)
    handler.context["config"].get_date_format = lambda: "quarterly"
    handler.context["config"].get_table_name = lambda: "sys_data_corporate_finance"
    saved = official_sync.pull_entities(handler, [
        _Job("000001.SZ", "20260101", "2026Q4"),
        _Job("000002.SZ", "20230701", "2026Q4"),
    ])
    assert saved == 5
    assert provider.asked[1] == [
        {"id": "000002.SZ", "start": "2023Q3", "end": "2026Q4"},
        {"id": "000001.SZ", "start": "2026Q1", "end": "2026Q4"},
    ]
    assert provider.synced[0][0] == ["000002.SZ"]
    assert provider.synced[-1] == (["000001.SZ"], "2026Q1", "2026Q4")


def test_inverted_range_is_skipped(capsys, monkeypatch):
    from core.modules.data_source.core.service import official_sync

    monkeypatch.setattr(official_sync, "_upsert", lambda handler, table, rows: None)
    provider = _EntityProvider({"files": [], "stocks": []})
    handler = _entity_handler(provider)
    saved = official_sync.pull_entities(handler, [_Job("000001.SZ", "20261016", "20261010")])
    assert saved == 0
    assert provider.asked is None
    assert "无需更新" in capsys.readouterr().out


def test_empty_range_does_not_count_as_finished(monkeypatch):
    from core.modules.data_source.core.service import official_sync
    from core.modules.data_source.core.service import renew_progress

    called = []
    monkeypatch.setattr(renew_progress, "remember_settled", lambda *args: called.append(args))
    official_sync._note_settled(
        object(),
        None,
        {"rows": [], "total": 0, "settled_through": "202512", "next_start": None},
    )
    assert called == []


def test_cache_rows_stay_with_the_covered_stock(monkeypatch):
    from core.modules.data_source.core.service import official_sync

    written = []
    monkeypatch.setattr(
        official_sync,
        "_upsert",
        lambda handler, table, rows: written.extend(rows),
    )

    class _Provider:
        def download(self, path):
            return (
                "id,date,close\n"
                "000001.SZ,20261002,1\n"
                "000003.SZ,20261002,2\n"
            ).encode()

    class _Config:
        def get_date_field(self):
            return "date"

        def get_group_by_key(self):
            return "id"

    handler = type("Handler", (), {})()
    handler.context = {"is_dry_run": False, "config": _Config()}
    saved = official_sync._import_snapshot(
        handler,
        _Provider(),
        "sys_data_stock_klines",
        "/api/recent.csv.gz",
        ["000001.SZ"],
        "20261001",
        "20261014",
    )
    assert saved == 1
    assert written == [{"id": "000001.SZ", "date": "20261002", "close": "1"}]


def test_blank_numbers_become_null():
    from core.modules.data_source.core.service import official_sync

    row = {
        "id": "002714.SZ",
        "date": "20240603",
        "pe": "",
        "dv_ttm": "1.515",
        "name": "",
    }
    official_sync._blank_as_null(
        {
            "fields": [
                {"name": "id", "type": "varchar"},
                {"name": "date", "type": "varchar"},
                {"name": "pe", "type": "float"},
                {"name": "dv_ttm", "type": "float"},
                {"name": "name", "type": "varchar"},
            ]
        },
        [row],
    )
    assert row["pe"] is None
    assert row["dv_ttm"] == "1.515"
    assert row["id"] == "002714.SZ"
    assert row["name"] == ""


def test_sync_batch_posts_the_stock_ids(monkeypatch):
    import io
    import json

    from core.modules.ntq_external.core.data_source.providers.ntq import (
        provider as ntq_provider,
    )
    from core.modules.ntq_external.core.data_source.providers.ntq.provider import NtqProvider

    seen = {}

    def urlopen_https(request, timeout=None, **_kwargs):
        seen["url"] = request.full_url
        seen["method"] = request.get_method()
        seen["body"] = json.loads(request.data.decode("utf-8"))
        body = json.dumps({
            "table": "sys_data_stock_klines",
            "rows": [{"id": "000001.SZ", "date": "20260102"}],
            "next_start": None,
            "settled_through": "20260131",
        }).encode()
        response = io.BytesIO(body)
        response.status = 200
        response.headers = {}
        return response

    monkeypatch.setattr(ntq_provider, "urlopen_https", urlopen_https)
    provider = NtqProvider({"token": "t", "base_url": "https://example.test"})
    page = provider.sync_batch(
        "sys_data_stock_klines",
        ["000001.SZ", "000002.SZ"],
        start="20260101",
        end="20260131",
    )
    assert seen["method"] == "POST"
    assert seen["url"].endswith("/api/v1/ntq-data/sync/sys_data_stock_klines")
    assert seen["body"] == {
        "ids": ["000001.SZ", "000002.SZ"],
        "start": "20260101",
        "end": "20260131",
    }
    assert page["rows"] == [{"id": "000001.SZ", "date": "20260102"}]
    assert page["settled_through"] == "20260131"


def test_sync_batch_reads_gzip_json(monkeypatch):
    import gzip
    import io
    import json

    from core.modules.ntq_external.core.data_source.providers.ntq import (
        provider as ntq_provider,
    )
    from core.modules.ntq_external.core.data_source.providers.ntq.provider import NtqProvider

    seen = {}

    def urlopen_https(request, timeout=None, **_kwargs):
        seen["accept_encoding"] = request.get_header("Accept-encoding")
        body = json.dumps({
            "table": "sys_data_stock_klines",
            "rows": [{"id": "000001.SZ", "date": "20260102"}],
            "next_start": None,
            "settled_through": "20260131",
        }).encode()
        response = io.BytesIO(gzip.compress(body))
        response.status = 200
        response.headers = {"Content-Encoding": "gzip"}
        return response

    monkeypatch.setattr(ntq_provider, "urlopen_https", urlopen_https)
    provider = NtqProvider({"token": "t", "base_url": "https://example.test"})
    page = provider.sync_batch(
        "sys_data_stock_klines",
        ["000001.SZ"],
        start="20260101",
        end="20260131",
    )
    assert seen["accept_encoding"] == "gzip"
    assert page["rows"] == [{"id": "000001.SZ", "date": "20260102"}]
    assert page["settled_through"] == "20260131"


def test_download_unpacks_transport_gzip(monkeypatch):
    import gzip
    import io

    from core.modules.ntq_external.core.data_source.providers.ntq import (
        provider as ntq_provider,
    )
    from core.modules.ntq_external.core.data_source.providers.ntq.provider import NtqProvider

    seen = {}

    def urlopen_https(request, timeout=None, **_kwargs):
        seen["accept_encoding"] = request.get_header("Accept-encoding")
        body = b"id,date\n000001.SZ,20260102\n"
        response = io.BytesIO(gzip.compress(body))
        response.status = 200
        response.headers = {"Content-Encoding": "gzip"}
        return response

    monkeypatch.setattr(ntq_provider, "urlopen_https", urlopen_https)
    provider = NtqProvider({"token": "t", "base_url": "https://example.test"})
    payload = provider.download("/api/v1/ntq-data/cache/renew/all/sys_data_stock_klines")
    packed = provider.download_pack(
        "sys_data_stock_klines",
        ["000001.SZ"],
        "20260101",
        "20260131",
    )
    assert seen["accept_encoding"] == "gzip"
    assert payload == b"id,date\n000001.SZ,20260102\n"
    assert packed == payload


def test_busy_wait_stops_when_the_slot_hold_is_over(monkeypatch):
    import io
    import urllib.error

    from core.modules.data_source.core.data_class.error import ProviderError
    from core.modules.ntq_external.core.data_source.providers.ntq import (
        provider as ntq_provider,
    )
    from core.modules.ntq_external.core.data_source.providers.ntq.provider import NtqProvider

    clock = {"t": 0.0}

    def urlopen_https(request, timeout=None, **_kwargs):
        raise urllib.error.HTTPError(
            request.full_url,
            429,
            "busy",
            {"Retry-After": "2"},
            io.BytesIO(b"{}"),
        )

    monkeypatch.setattr(ntq_provider, "urlopen_https", urlopen_https)
    monkeypatch.setattr(ntq_provider.time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(
        ntq_provider.time,
        "sleep",
        lambda pause: clock.__setitem__("t", clock["t"] + pause),
    )
    provider = NtqProvider({"token": "t", "base_url": "https://example.test"})
    with pytest.raises(ProviderError):
        provider.sync("sys_data_stock_klines", entity_id="000001.SZ")
    assert clock["t"] == 120.0
