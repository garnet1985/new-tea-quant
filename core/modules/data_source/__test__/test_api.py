#!/usr/bin/env python3
"""DataSourceManager facade API contract tests（对齐 API.md）。"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.force_run


class TestDataSourceApi(unittest.TestCase):
    def test_facade_export(self):
        import core.modules.data_source as pkg

        from core.modules.data_source import DataSourceManager

        self.assertEqual(pkg.__all__, ["DataSourceManager"])
        self.assertTrue(callable(DataSourceManager))

    def test_public_methods_present(self):
        from core.modules.data_source import DataSourceManager

        mgr = DataSourceManager()
        for name in (
            "renew",
            "resolve_renew_target",
            "list_renew_targets",
            "format_renew_targets_help",
            "execute",
            "task_catalog",
            "sources_needing_renew",
        ):
            self.assertTrue(callable(getattr(mgr, name)), name)
        self.assertTrue(callable(DataSourceManager.format_renew_targets_help))
        self.assertTrue(callable(DataSourceManager.get_data_end_meta))
        self.assertTrue(callable(DataSourceManager.resolve_freshness_end_date))
        self.assertTrue(callable(DataSourceManager.get_data_end_meta_light))
        self.assertTrue(callable(DataSourceManager.get_provider))
        self.assertTrue(
            callable(DataSourceManager.fetch_real_world_latest_completed_trading_date)
        )
        self.assertTrue(
            callable(DataSourceManager.ensure_calendar_real_world_fetcher_registered)
        )
        self.assertTrue(callable(DataSourceManager.clear_finished_runs))
        self.assertTrue(callable(DataSourceManager.discover_mappings))
        self.assertTrue(callable(mgr.discover_mappings))
        self.assertTrue(callable(mgr.discover_config))

    def test_contracts_symbols_expanded(self):
        from core.modules.data_source.contracts import (
            ApiConfig,
            ApiJob,
            ApiJobBundle,
            BaseHandler,
            BaseProvider,
            DataSourceConfig,
            DataSourceConfigError,
            DataSourceHooks,
            NormalizationHelper,
            ProviderError,
            ONE_CLICK_ALWAYS_RENEW_KEYS,
            RESERVED_DEPENDENCY_KEYS,
            UpdateMode,
            map_columns,
        )

        self.assertTrue(issubclass(BaseHandler, object))
        self.assertTrue(issubclass(BaseProvider, object))
        self.assertTrue(issubclass(DataSourceHooks, object))
        self.assertTrue(callable(map_columns))
        self.assertTrue(ApiJob is not None)
        self.assertTrue(ApiJobBundle is not None)
        self.assertTrue(DataSourceConfig is not None)
        self.assertTrue(ApiConfig is not None)
        self.assertTrue(hasattr(NormalizationHelper, "apply_field_mapping"))
        self.assertEqual(UpdateMode.INCREMENTAL.value, "incremental")
        self.assertTrue(issubclass(ProviderError, Exception))
        self.assertTrue(issubclass(DataSourceConfigError, Exception))
        self.assertIn("latest_completed_trading_date", RESERVED_DEPENDENCY_KEYS)
        self.assertIn("adj_factor_event", ONE_CLICK_ALWAYS_RENEW_KEYS)

    def test_clear_finished_runs_delegates(self):
        from core.modules.data_source import DataSourceManager

        with patch(
            "core.modules.data_source.core.service.run_status.clear_finished_runs",
            return_value=["run-abc"],
        ) as clear:
            removed = DataSourceManager.clear_finished_runs()
        clear.assert_called_once_with(parent=None)
        self.assertEqual(removed, ["run-abc"])

    def test_resolve_renew_target_empty_raises(self):
        from core.modules.data_source import DataSourceManager

        mgr = DataSourceManager()
        with self.assertRaises(ValueError):
            mgr.resolve_renew_target("")

    def test_renew_delegates_to_execute(self):
        from core.modules.data_source import DataSourceManager

        mgr = DataSourceManager()
        with patch.object(mgr, "resolve_renew_target", return_value="stock_klines") as resolve:
            with patch.object(mgr, "execute") as execute:
                mgr.renew(table_name="sys_data_stock_klines", force=True)
        resolve.assert_called_once_with("sys_data_stock_klines")
        execute.assert_called_once_with(
            sources=("stock_klines",), force=True, progress_id=None
        )

    def test_renew_all_delegates_to_execute(self):
        from core.modules.data_source import DataSourceManager

        mgr = DataSourceManager()
        with patch.object(mgr, "execute") as execute:
            mgr.renew(table_name=None, force=False)
        execute.assert_called_once_with(sources=None, force=False, progress_id=None)

    def test_list_renew_targets_shape(self):
        from core.modules.data_source import DataSourceManager
        from core.modules.data_source.core.data_class.handler_mapping import HandlerMapping

        mgr = DataSourceManager()
        mapping = HandlerMapping(
            {"stock_klines": {"is_enabled": True, "handler": "StockKlinesHandler"}}
        )
        cfg = MagicMock()
        cfg.get_table_name.return_value = "sys_data_stock_klines"
        with patch.object(mgr, "_flush_cache"):
            with patch.object(mgr, "_discover_mappings", return_value=mapping):
                with patch.object(mgr, "_discover_config", return_value=cfg):
                    rows = mgr.list_renew_targets()
        self.assertEqual(rows, [{"source": "stock_klines", "table": "sys_data_stock_klines"}])

if __name__ == "__main__":
    unittest.main()
