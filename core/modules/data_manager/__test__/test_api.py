#!/usr/bin/env python3
"""DataManager facade API contract tests（对齐 API.md）。"""

from __future__ import annotations

import unittest

import pytest

pytestmark = pytest.mark.force_run


class TestDataManagerApi(unittest.TestCase):
    def test_facade_export(self):
        import core.modules.data_manager as pkg

        from core.modules.data_manager import DataManager

        self.assertEqual(pkg.__all__, ["DataManager"])
        self.assertTrue(callable(DataManager))

    def test_domain_properties_after_init(self):
        from core.modules.data_manager import DataManager

        dm = DataManager(force_new=True, is_verbose=False)
        for name in (
            "stock",
            "macro",
            "calendar",
            "index",
            "sw",
            "db_cache",
            "backup_restore",
            "service",
        ):
            self.assertTrue(hasattr(dm, name), name)
            getattr(dm, name)

    def test_get_table_and_physical_name(self):
        from core.modules.data_manager import DataManager
        from core.modules.data_manager.contracts import BaseTableNames

        dm = DataManager(force_new=True, is_verbose=False)
        model = dm.get_table(BaseTableNames.STOCK_LIST.value)
        self.assertIsNotNone(model)
        physical = dm.get_physical_table_name(BaseTableNames.STOCK_LIST.value)
        self.assertTrue(str(physical))

    def test_list_tables(self):
        from core.modules.data_manager import DataManager
        from core.modules.data_manager.contracts import BaseTableNames

        dm = DataManager(force_new=True, is_verbose=False)
        names = dm.list_tables()
        self.assertIsInstance(names, list)
        self.assertIn(BaseTableNames.STOCK_LIST.value, names)
        self.assertEqual(names, sorted(names))

    def test_user_table_facade_methods(self):
        from core.modules.data_manager import DataManager

        for name in (
            "scaffold_user_table",
            "write_user_table_files",
            "validate_user_table",
            "ensure_user_table",
            "describe_table",
            "list_tables_by_owner",
            "export_adj_factor_events_csv",
            "rediscover_tables",
        ):
            self.assertTrue(callable(getattr(DataManager, name)), name)

    def test_list_tables_by_owner_and_describe(self):
        from core.modules.data_manager import DataManager
        from core.modules.data_manager.contracts import BaseTableNames

        dm = DataManager(force_new=True, is_verbose=False)
        listed = dm.list_tables_by_owner(owner="sys")
        self.assertTrue(listed.get("ok"))
        self.assertIn(BaseTableNames.STOCK_LIST.value, listed.get("tables") or [])
        desc = dm.describe_table(table_name=BaseTableNames.STOCK_LIST.value)
        self.assertTrue(desc.get("ok"))
        self.assertEqual(desc.get("owner"), "sys")

    def test_normalize_delist_date(self):
        from core.modules.data_manager import DataManager

        self.assertIsNone(DataManager.normalize_delist_date("0"))
        self.assertIsNone(DataManager.normalize_delist_date(0.0))
        self.assertEqual(DataManager.normalize_delist_date("20200101"), "20200101")

    def test_register_calendar_real_world_fetcher(self):
        from core.modules.data_manager import DataManager

        def _fetcher():
            return ("20250520", "test")

        DataManager.register_calendar_real_world_fetcher(_fetcher)
        DataManager.register_calendar_real_world_fetcher(None)

    def test_attach_data_service(self):
        from core.modules.data_manager import DataManager

        dm = DataManager(force_new=True, is_verbose=False)
        svc = dm.attach_data_service()
        self.assertIsNotNone(svc)
        self.assertIs(dm.service, svc)
        self.assertTrue(hasattr(svc, "stock"))

    def test_contracts_exports(self):
        from core.modules.data_manager import contracts

        self.assertIn("TagDataService", contracts.__all__)
        self.assertIn("TagDbUnavailable", contracts.__all__)
        self.assertIn("normalize_delist_date", contracts.__all__)

    def test_contracts_base_table_names(self):
        from pathlib import Path

        from core.modules.data_manager.contracts import BaseTableNames

        self.assertEqual(BaseTableNames.STOCK_LIST.value, "sys_data_stock_list")
        self.assertEqual(BaseTableNames.STOCK_KLINES.value, "sys_data_stock_klines")
        self.assertEqual(
            BaseTableNames.ADJ_FACTOR_EVENTS.value, "sys_data_adj_factor_events"
        )

        # 枚举 ⊆ core/tables schema.name（防漂移）
        root = Path(__file__).resolve().parents[3] / "tables"
        discovered: set[str] = set()
        for schema_py in root.rglob("schema.py"):
            ns: dict = {}
            exec(schema_py.read_text(encoding="utf-8"), ns)
            schema = ns.get("schema") or {}
            name = schema.get("name") if isinstance(schema, dict) else None
            if name:
                discovered.add(str(name))
        missing = [m.value for m in BaseTableNames if m.value not in discovered]
        self.assertEqual(missing, [], f"BaseTableNames 有未在 core/tables 出现的名: {missing}")

    def test_singleton_helpers(self):
        from core.modules.data_manager import DataManager

        DataManager.reset_instance()
        a = DataManager(is_verbose=False)
        self.assertIs(DataManager.get_instance(), a)
        b = DataManager(is_verbose=False)
        self.assertIs(b, a)
        DataManager.reset_instance()
        self.assertIsNone(DataManager.get_instance())

    def test_duckdb_pool_holder_resolver_and_restore_api(self):
        from core.infra.db import Db
        from core.modules.data_manager import DataManager

        DataManager.ensure_duckdb_pool_holder_resolver()
        DataManager.reset_instance()
        dm = DataManager(is_verbose=False)
        self.assertIs(Db.duckdb.worker_pool.ensure_holder_restored(None), dm)
        self.assertTrue(callable(DataManager.ensure_restored_after_worker_pool))
        self.assertTrue(callable(DataManager.bind_as_default_instance))
        self.assertTrue(callable(DataManager.bind_prepared_database))
        DataManager.reset_instance()

    def test_bind_prepared_database_skips_initialize(self):
        from unittest.mock import MagicMock, patch

        from core.modules.data_manager import DataManager

        db = MagicMock()
        db.engine._initialized = True
        with patch.object(DataManager, "_discover_tables") as discover, patch.object(
            DataManager, "attach_data_service"
        ) as attach, patch.object(DataManager, "initialize") as initialize:
            dm = DataManager.bind_prepared_database(db)
        try:
            discover.assert_called_once()
            attach.assert_called_once()
            initialize.assert_not_called()
            self.assertIs(dm.db, db)
            self.assertTrue(dm._initialized)
            self.assertTrue(db.engine._initialized)
            self.assertIs(DataManager.get_instance(), dm)
        finally:
            DataManager.reset_instance()

    def test_sample_universe_namespace(self):
        from core.modules.data_manager import DataManager

        su = DataManager.sample_universe
        for name in (
            "count",
            "ids",
            "csv_path",
            "directory",
            "invalidate_cache",
            "is_active",
            "slice_stock_list",
            "slice_stock_list_in_dependencies",
            "filter_records",
            "filter_paired",
            "prune",
        ):
            self.assertTrue(callable(getattr(su, name)), name)
        self.assertEqual(su.DEFAULT_COUNT, 500)


if __name__ == "__main__":
    unittest.main()
