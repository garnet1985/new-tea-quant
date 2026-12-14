"""API contract tests for modules.strategy Facade（对齐 API.md）。"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import pytest

from core.modules.strategy import Strategy
from core.modules.strategy.core import strategy as strategy_mod
from core.modules.strategy import contracts as strategy_contracts
from core.modules.strategy.contracts import (
    AsOfSlice,
    AssumptionTemplate,
    EnumResult,
    GoalAchievementRow,
    Investment,
    JobBundleLoader,
    KNOWN_SAMPLING_STRATEGIES,
    Lifecycle,
    Opportunity,
    PriceInvestmentRow,
    SimulateKind,
    StatusTagPolicy,
    StrategyContext,
    StrategyHooks,
    StrategySettings,
    VALID_ALLOCATION_MODES,
    WorkbenchStep,
    WorkbenchVersionId,
)

pytestmark = pytest.mark.force_run


class TestStrategyApi(unittest.TestCase):
    def test_facade_export(self) -> None:
        import core.modules.strategy as pkg

        self.assertEqual(pkg.__all__, ["Strategy"])
        self.assertFalse(hasattr(pkg, "BackTestPipelines"))
        self.assertFalse(hasattr(pkg, "DiscoveryService"))

    def test_public_methods(self) -> None:
        for name in (
            "scan",
            "scan_page_context",
            "scan_readiness",
            "scan_block_reason",
            "scan_default_demo",
            "scan_run",
            "enumerate",
            "price_factor",
            "portfolio",
            "decision_open",
            "decision_list",
            "decision_delete",
            "decision_repl",
            "simulate",
            "list_strategies",
            "list_enabled_strategies",
            "list_enabled_keys",
            "list_strategy_infos",
            "find",
            "get_strategy_info",
            "resolve",
            "resolve_folder",
            "load_price_entity_investments",
            "price_overall_report_path",
            "present_report",
            "attribute_enumerate",
            "attribute_price",
            "attribute_portfolio",
            "present_campaign",
            "rolling",
            "present_rolling",
            "resolve_simulation_output_dirs",
            "is_valid_path",
            "prune_simulation_results",
            "prune_scan_results",
            "delete_simulation_version",
            "export_package",
            "import_package",
            "latest_completed_trading_date",
            "scaffold_from_template",
            "apply_settings_patch",
            "validate_artifact",
            "get_pipeline_progress",
            "get_scan_progress",
            "seed_pipeline_progress",
            "seed_scan_progress",
            "bind_pipeline_progress",
            "load_hooks_class",
            "fetch_workbench_latest",
            "fetch_workbench_by_version",
            "list_workbench_versions",
            "parse_workbench_version_id",
            "workbench_ui_flags",
            "probe_attribute_status",
            "load_attribution_report",
            "probe_rolling_readiness",
            "rolling_report_path",
            "parse_version_id",
            "build_portfolio_event_timeline",
        ):
            self.assertTrue(callable(getattr(Strategy, name)), name)
        self.assertFalse(hasattr(Strategy, "set_simulation_version_pinned"))

    def test_contracts_enums(self) -> None:
        self.assertEqual(SimulateKind.ENUMERATE.value, "enum")
        self.assertEqual(SimulateKind.PRICE_FACTOR.value, "price")
        self.assertEqual(SimulateKind.PORTFOLIO.value, "portfolio")
        self.assertEqual(SimulateKind.FULL.value, "full")
        self.assertEqual(WorkbenchStep.ENUM.value, "enum")
        self.assertEqual(
            WorkbenchStep.PRICE.to_simulate_kind(), SimulateKind.PRICE_FACTOR
        )

    def test_contracts_hook_and_data_types(self) -> None:
        self.assertTrue(issubclass(StrategyHooks, object))
        self.assertEqual(StrategyContext.__name__, "StrategyContext")
        opp = Opportunity(stock={}, record_of_today={"close": 1.0})
        self.assertEqual(opp.trigger_price, 1.0)
        self.assertTrue(Investment is not None)
        self.assertTrue(hasattr(AsOfSlice, "ready_date_by_entity"))
        self.assertTrue(hasattr(AsOfSlice, "slice_contracts"))
        self.assertTrue(hasattr(AsOfSlice, "base_bar"))
        self.assertTrue(hasattr(AsOfSlice, "bar_time_key"))
        self.assertTrue(hasattr(JobBundleLoader, "load"))
        self.assertIs(WorkbenchVersionId, strategy_contracts.WorkbenchVersionId)
        self.assertEqual(WorkbenchVersionId.parse("v3"), 3)
        self.assertTrue(issubclass(StrategySettings, object))
        self.assertIn("equal_capital", VALID_ALLOCATION_MODES)
        self.assertIn("continuous", KNOWN_SAMPLING_STRATEGIES)
        self.assertTrue(hasattr(AssumptionTemplate, "KNOWN"))
        self.assertTrue(hasattr(StatusTagPolicy, "KNOWN_TAGS"))
        self.assertEqual(strategy_contracts.ATTRIBUTION_REPORT_FILE, "report.json")
        self.assertIn("attribution.py", strategy_contracts.ATTRIBUTION_EXAMPLE_PATH)
        self.assertTrue(issubclass(Lifecycle, str))
        self.assertTrue(issubclass(EnumResult, object))
        self.assertTrue(issubclass(GoalAchievementRow, object))
        self.assertTrue(issubclass(PriceInvestmentRow, object))
        self.assertNotIn("ProgressRecorder", strategy_contracts.__all__)

    def test_list_strategies_delegates_to_discovery(self) -> None:
        info = MagicMock()
        info.id.return_value = "demo/x"
        info.unique_relative_path = "demo/x"
        info.key = "x"
        info.is_enabled = True
        info.display_name = "X"
        info.settings = {}
        info.resolved_folder.return_value = "/tmp/x"
        with patch.object(
            strategy_mod.DiscoveryService,
            "discover_strategies",
            return_value=[info],
        ) as discover:
            names = Strategy.list_strategies()
        discover.assert_called_once()
        self.assertEqual(names, ["demo/x"])

    def test_list_enabled_strategies_delegates(self) -> None:
        info = MagicMock()
        info.id.return_value = "demo/y"
        info.unique_relative_path = "demo/y"
        info.key = "y"
        info.is_enabled = True
        info.display_name = "Y"
        info.settings = {}
        info.resolved_folder.return_value = "/tmp/y"
        with patch.object(
            strategy_mod.DiscoveryService,
            "get_enabled_strategies",
            return_value=[info],
        ) as discover:
            names = Strategy.list_enabled_strategies()
            keys = Strategy.list_enabled_keys()
        discover.assert_called()
        self.assertEqual(names, ["demo/y"])
        self.assertEqual(keys, ["y"])

    def test_get_strategy_info_found_and_missing(self) -> None:
        info = MagicMock()
        info.id.return_value = "demo/z"
        info.unique_relative_path = "demo/z"
        info.key = "z"
        info.is_enabled = True
        info.display_name = "Z"
        info.folder = "/tmp/z"
        info.settings = {"a": 1}
        info.resolved_folder.return_value = "/tmp/z"
        with patch.object(
            strategy_mod.DiscoveryService,
            "discover_strategies",
            return_value=[info],
        ):
            found = Strategy.get_strategy_info("demo/z")
            by_key = Strategy.find("z")
            missing = Strategy.get_strategy_info("nope")
        self.assertEqual(found["key"], "z")
        self.assertEqual(found["unique_relative_path"], "demo/z")
        self.assertEqual(found["display_name"], "Z")
        self.assertEqual(by_key["key"], "z")
        self.assertIsNone(missing)
        with patch.object(
            strategy_mod.DiscoveryService,
            "get_enabled_strategies",
            return_value=[info],
        ):
            enabled = Strategy.find("z", enabled_only=True)
        self.assertEqual(enabled["key"], "z")

    def test_is_valid_path(self) -> None:
        self.assertTrue(Strategy.is_valid_path("demo/random_v1"))
        self.assertFalse(Strategy.is_valid_path("demo/市值"))
        self.assertFalse(Strategy.is_valid_path(""))

    def test_delete_simulation_version_invalid(self) -> None:
        for bad in (0, "v0", "nope", ""):
            out = Strategy.delete_simulation_version("demo/x", bad)
            self.assertFalse(out.get("ok"), bad)
            self.assertEqual(out.get("error"), "version_id 无效")

    def test_delete_simulation_version_delegates(self) -> None:
        import core.modules.strategy.core.services.artifacts as artifacts_mod

        with patch.object(
            artifacts_mod.ArtifactRetention,
            "clear_by_version",
            return_value={"ok": True, "deleted": True, "version_id": "v3"},
        ) as clear:
            out = Strategy.delete_simulation_version("demo/x", "v3")
        clear.assert_called_once_with("demo/x", 3)
        self.assertTrue(out["ok"])

    def test_simulate_full_raises(self) -> None:
        with patch(
            "core.infra.project_context.ProjectContext.has_base_data",
            return_value=True,
        ):
            with patch.object(
                strategy_mod.DiscoveryService,
                "find_strategy",
                return_value=MagicMock(),
            ):
                with self.assertRaises(ValueError):
                    Strategy.simulate("any", kind=SimulateKind.FULL)


if __name__ == "__main__":
    unittest.main()
