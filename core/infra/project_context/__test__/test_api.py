#!/usr/bin/env python3
"""对齐根目录 API.md 的契约测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

import pytest

from core.infra.project_context import ProjectContext
from core.infra.project_context.contracts import (
    DATA_PACKAGE_KINDS,
    DEFAULT_DUCKDB_DOMAINS,
    DUCKDB_DOMAIN_FILES,
    MEMBERSHIP_TOKEN_FILE_NAME,
    OverridableConfigNotFoundError,
    SUPPORTED_DB_TYPES,
)

pytestmark = pytest.mark.force_run


class TestApi(unittest.TestCase):
    """ProjectContext API 契约测试"""

    def test_facade_export(self):
        """facade 导出 path / config / meta / cache / discovery / types namespace"""
        import core.infra.project_context as pkg

        self.assertEqual(pkg.__all__, ["ProjectContext"])
        for ns in ("path", "config", "meta", "cache", "discovery", "types"):
            self.assertTrue(hasattr(ProjectContext, ns), f"missing namespace: {ns}")
        self.assertTrue(callable(ProjectContext.has_base_data))

    def test_path_no_removed_ai_compat_aliases(self):
        """0.2.2 起不再暴露 get_ai_* 路径兼容别名"""
        for name in ("get_ai_root", "get_ai_providers_directory", "get_ai_provider_directory"):
            self.assertFalse(hasattr(ProjectContext.path, name), name)

    def test_path_namespace_methods(self):
        """path namespace 包含文档化路径 API"""
        methods = [
            "get_project_root",
            "get_venv_python",
            "get_sys_python",
            "get_python",
            "get_core_root",
            "get_userspace_root",
            "resolve_userspace_target",
            "get_strategies_root",
            "get_tags_root",
            "get_series_relation_root",
            "get_series_relation_directory",
            "get_series_relation_settings_path",
            "get_series_relation_results_directory",
            "get_strategy_directory",
            "get_tag_directory",
            "coerce_strategy_folder",
            "get_backup_data_directory",
            "get_strategy_simulations_directory",
            "get_llm_providers_directory",
            "get_llm_provider_directory",
            "is_safe_extension_id",
            "get_membership_directory",
            "get_membership_token_file",
        ]
        for method_name in methods:
            method = getattr(ProjectContext.path, method_name)
            self.assertTrue(callable(method), f"{method_name} should be callable")

    def test_config_namespace_methods(self):
        """config namespace 包含配置加载 API"""
        methods = [
            "load_core_config",
            "load_database_config",
            "load_data_config",
            "load_ui_config",
            "get_ui_dev_port",
            "get_ui_bff_port",
            "get_ui_listen_ports",
            "get_default_start_date",
            "get_assumed_latest_completed_trading_date",
            "get_use_sample_stock_list",
            "get_decimal_places",
            "get_database_type",
            "merge_market_rules_dicts",
        ]
        for method_name in methods:
            method = getattr(ProjectContext.config, method_name)
            self.assertTrue(callable(method), f"{method_name} should be callable")

    def test_meta_namespace_methods(self):
        for method_name in ("core_version", "core_info"):
            self.assertTrue(callable(getattr(ProjectContext.meta, method_name)))

    def test_cache_namespace_methods(self):
        self.assertTrue(callable(ProjectContext.cache.clear_userspace_cache))

    def test_discovery_namespace_methods(self):
        for method_name in ("discover_configs", "load_overridable_config"):
            self.assertTrue(callable(getattr(ProjectContext.discovery, method_name)))
        self.assertFalse(hasattr(ProjectContext.discovery, "find_in_tree"))

    def test_types_namespace_symbols(self):
        self.assertTrue(
            issubclass(
                ProjectContext.types.OverridableConfigNotFoundError,
                FileNotFoundError,
            )
        )
        self.assertIn("data", ProjectContext.types.DEFAULT_DUCKDB_DOMAINS)
        self.assertTrue(ProjectContext.types.DUCKDB_DOMAIN_FILES)
        self.assertIn("duckdb", ProjectContext.types.SUPPORTED_DB_TYPES)
        self.assertEqual(ProjectContext.types.DATA_PACKAGE_KINDS, DATA_PACKAGE_KINDS)
        self.assertEqual(
            ProjectContext.types.MEMBERSHIP_TOKEN_FILE_NAME,
            MEMBERSHIP_TOKEN_FILE_NAME,
        )
        self.assertEqual(
            ProjectContext.path.get_membership_token_file().name,
            MEMBERSHIP_TOKEN_FILE_NAME,
        )

    def test_path_coerce_strategy_folder(self):
        rel = "demo/example"
        folder = ProjectContext.path.coerce_strategy_folder(rel)
        self.assertIsInstance(folder, Path)
        self.assertEqual(folder, ProjectContext.path.get_strategies_root() / rel)

    def test_path_get_backup_data_directory(self):
        backup_data = ProjectContext.path.get_backup_data_directory()
        self.assertIsInstance(backup_data, Path)
        self.assertEqual(backup_data.parent, ProjectContext.path.get_backup_directory())

    def test_path_get_project_root(self):
        root = ProjectContext.path.get_project_root()
        self.assertIsInstance(root, Path)
        self.assertTrue(root.is_absolute())
        self.assertTrue(root.exists())

    def test_path_get_python_resolvers(self):
        venv_py = ProjectContext.path.get_venv_python()
        sys_py = ProjectContext.path.get_sys_python()
        chosen = ProjectContext.path.get_python()
        self.assertIsInstance(venv_py, Path)
        self.assertIsInstance(sys_py, Path)
        self.assertTrue(sys_py.is_file())
        if venv_py.is_file():
            self.assertEqual(chosen, venv_py)
            self.assertEqual(
                ProjectContext.path.get_python(allow_sys_fallback=False),
                venv_py,
            )
        else:
            self.assertEqual(chosen, sys_py)
            with self.assertRaises(FileNotFoundError):
                ProjectContext.path.get_python(allow_sys_fallback=False)

    def test_path_get_core_root(self):
        core_root = ProjectContext.path.get_core_root()
        self.assertIsInstance(core_root, Path)
        self.assertEqual(core_root.name, "core")
        self.assertTrue(core_root.exists())

    def test_path_get_userspace_root(self):
        userspace = ProjectContext.path.get_userspace_root()
        self.assertIsInstance(userspace, Path)
        self.assertTrue(userspace.is_absolute())

    def test_config_load_core_config(self):
        settings = ProjectContext.config.load_core_config("data")
        self.assertIsInstance(settings, dict)
        self.assertTrue(settings)

    def test_config_load_core_config_missing_returns_empty(self):
        settings = ProjectContext.config.load_core_config("nonexistent_core_config_xyz")
        self.assertEqual(settings, {})

    def test_config_get_default_start_date(self):
        start_date = ProjectContext.config.get_default_start_date()
        self.assertIsInstance(start_date, str)

    def test_config_ui_ports(self):
        self.assertEqual(ProjectContext.config.get_ui_dev_port(), 8000)
        self.assertEqual(ProjectContext.config.get_ui_bff_port(), 8888)
        self.assertEqual(
            ProjectContext.config.get_ui_listen_ports(),
            (8000, 8888),
        )

    def test_meta_core_version(self):
        version = ProjectContext.meta.core_version()
        self.assertIsInstance(version, str)
        self.assertTrue(version)

    def test_meta_core_info(self):
        info = ProjectContext.meta.core_info()
        self.assertIsInstance(info, dict)
        self.assertIn("version", info)
        self.assertEqual(info["version"], ProjectContext.meta.core_version())

    def test_cache_clear_userspace_cache(self):
        self.assertIsNone(ProjectContext.cache.clear_userspace_cache())

    def test_discovery_discover_configs(self):
        configs = ProjectContext.discovery.discover_configs()
        self.assertIsInstance(configs, list)

    def test_discovery_load_overridable_config_success(self):
        try:
            config = ProjectContext.discovery.load_overridable_config("database", "common")
            self.assertIsInstance(config, dict)
        except OverridableConfigNotFoundError:
            pass

    def test_discovery_load_overridable_config_not_found(self):
        with self.assertRaises(OverridableConfigNotFoundError):
            ProjectContext.discovery.load_overridable_config(
                "nonexistent_domain", "nonexistent_config"
            )


class TestContracts(unittest.TestCase):
    """ProjectContext contracts 类型与常量"""

    def test_overridable_config_not_found_error(self):
        self.assertTrue(issubclass(OverridableConfigNotFoundError, FileNotFoundError))

    def test_duckdb_defaults(self):
        self.assertIn("data", DEFAULT_DUCKDB_DOMAINS)
        self.assertTrue(DUCKDB_DOMAIN_FILES)
        self.assertIn("duckdb", SUPPORTED_DB_TYPES)

    def test_merge_market_rules_dicts_on_facade(self):
        self.assertTrue(callable(ProjectContext.config.merge_market_rules_dicts))


class TestEdgeCases(unittest.TestCase):
    """边界测试"""

    def test_empty_strategy_name_raises(self):
        with self.assertRaises(ValueError):
            ProjectContext.path.get_strategy_directory("")

    def test_empty_tag_name(self):
        tag_dir = ProjectContext.path.get_tag_directory("")
        self.assertIsInstance(tag_dir, Path)

    def test_multiple_cache_clears(self):
        ProjectContext.cache.clear_userspace_cache()
        ProjectContext.cache.clear_userspace_cache()
        userspace = ProjectContext.path.get_userspace_root()
        self.assertIsInstance(userspace, Path)


if __name__ == "__main__":
    unittest.main()
