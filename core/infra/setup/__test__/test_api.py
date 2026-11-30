#!/usr/bin/env python3
"""对齐根目录 API.md 的契约测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

import pytest

from core.infra.setup import Setup
from core.infra.setup.contracts import CliInstallScope, InstallProfileName

pytestmark = pytest.mark.force_run


class TestSetupApi(unittest.TestCase):
    def test_facade_export(self):
        import core.infra.setup as pkg

        self.assertEqual(pkg.__all__, ["Setup"])
        for name in ("env", "runtime", "artifacts", "meta", "trace", "license", "types"):
            self.assertTrue(hasattr(Setup, name))

    def test_env_methods(self):
        for name in (
            "repo_root",
            "venv_python",
            "in_virtualenv",
            "ensure_sys_path",
            "to_root_dir",
            "ensure_venv",
            "ensure_venv_for_setup_step",
            "requirements_txt",
            "ui_bff_requirements",
            "ui_fed_root",
        ):
            self.assertTrue(callable(getattr(Setup.env, name)))
        root = Setup.env.repo_root()
        self.assertIsInstance(root, Path)
        self.assertTrue((root / "core" / "system.json").is_file())
        self.assertEqual(Setup.env.ui_fed_root(), root / "core" / "ui" / "fed")

    def test_runtime_methods(self):
        for name in (
            "needs_install",
            "cli_install_scope",
            "install_cli",
            "ensure_cli_install",
            "bind_install_progress_dir",
            "read_import_progress",
            "set_package_fetcher",
            "set_data_session_provider",
            "import_data_pack",
            "install_ui",
            "check_ui_prerequisites",
            "launch_ui",
            "set_ui_dev_mode",
            "fed_build_ready",
            "userspace_ready",
            "pipeline_ready",
            "mark_cli_ready",
            "mark",
            "session_state_path",
            "new_session_state",
            "load_session_state",
            "save_session_state",
            "wants_skip_input",
            "failure_message",
            "write_database_install_config",
            "build_import_plan",
            "describe_data_packages",
            "open_install",
            "begin_install_step",
            "finish_install_step",
            "pause_install_step",
            "close_install",
            "fail_install",
        ):
            self.assertTrue(callable(getattr(Setup.runtime, name)))

    def test_artifacts_meta_trace(self):
        self.assertTrue(callable(Setup.artifacts.package_userspace))
        self.assertTrue(callable(Setup.artifacts.export_demo_data))
        self.assertTrue(callable(Setup.artifacts.clear_static_data_packages))
        self.assertTrue(callable(Setup.artifacts.load_stock_universe))
        self.assertTrue(callable(Setup.artifacts.sample_stratified_stock_pool))
        self.assertTrue(callable(Setup.artifacts.log_sampling_report))
        self.assertTrue(callable(Setup.meta.load_step_meta))
        self.assertTrue(callable(Setup.trace.install_complete))
        self.assertTrue(callable(Setup.trace.install_step_failed))
        self.assertTrue(callable(Setup.trace.app_start))
        self.assertTrue(callable(Setup.trace.ensure_install_id))
        self.assertTrue(callable(Setup.license.is_accepted))
        self.assertTrue(callable(Setup.license.ensure_accepted))
        self.assertTrue(callable(Setup.license.entry_path))
        self.assertTrue(callable(Setup.license.apply_trace_consent))
        self.assertTrue(callable(Setup.license.status_payload))
        self.assertTrue(callable(Setup.license.accept))
        self.assertTrue(callable(Setup.license.exit_process_soon))

    def test_types(self):
        self.assertIs(Setup.types.InstallProfileName, InstallProfileName)
        self.assertIs(Setup.types.CliInstallScope, CliInstallScope)

    def test_meta_load_step_shape(self):
        steps = Setup.meta.load_step_meta(ui_only=True)
        self.assertIsInstance(steps, list)
        if steps:
            self.assertIn("id", steps[0])

    def test_cli_install_scope_value(self):
        scope = Setup.runtime.cli_install_scope()
        self.assertIn(scope, ("full", "deps_only", "none"))
