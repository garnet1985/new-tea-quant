#!/usr/bin/env python3
"""sources_needing_renew：always-renew keys 不被 freshness 跳过。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from core.modules.data_source.const import ONE_CLICK_ALWAYS_RENEW_KEYS

pytestmark = pytest.mark.force_run


def test_one_click_always_renew_includes_adj_when_up_to_date():
    assert "adj_factor_event" in ONE_CLICK_ALWAYS_RENEW_KEYS

    from core.modules.data_source import DataSourceManager

    enabled = {
        "stock_list": {"is_enabled": True, "weight": 100},
        "adj_factor_event": {
            "is_enabled": True,
            "weight": 90,
            "depends_on": ["stock_list"],
        },
        "stock_klines": {
            "is_enabled": True,
            "weight": 95,
            "depends_on": ["stock_list"],
        },
    }
    mappings = MagicMock()
    mappings.get_enabled.return_value = enabled

    cfg = object()
    dm = SimpleNamespace(_initialized=True)

    def fake_status(*, source_key, config, mappings, data_manager):
        # 全部标成已跟上；若无 pin，一键会空跑
        return "up_to_date", "已经更新", ""

    mgr = DataSourceManager()
    with (
        patch.object(mgr, "_flush_cache"),
        patch.object(mgr, "_discover_mappings", return_value=mappings),
        patch.object(mgr, "_discover_config", return_value=cfg),
        patch.object(mgr, "evaluate_update_status", side_effect=fake_status),
        patch(
            "core.modules.data_manager.DataManager.get_instance",
            return_value=dm,
        ),
        patch.object(
            DataSourceManager,
            "builtin_source_keys",
            staticmethod(
                lambda: frozenset(
                    {"stock_list", "adj_factor_event", "stock_klines"}
                )
            ),
        ),
    ):
        keys = mgr.sources_needing_renew()

    assert keys == ["adj_factor_event"]


def test_one_click_always_renew_skipped_when_disabled():
    from core.modules.data_source import DataSourceManager

    enabled = {
        "stock_klines": {"is_enabled": True, "weight": 95},
    }
    mappings = MagicMock()
    mappings.get_enabled.return_value = enabled
    cfg = object()
    dm = SimpleNamespace(_initialized=True)

    mgr = DataSourceManager()
    with (
        patch.object(mgr, "_flush_cache"),
        patch.object(mgr, "_discover_mappings", return_value=mappings),
        patch.object(mgr, "_discover_config", return_value=cfg),
        patch.object(
            mgr,
            "evaluate_update_status",
            return_value=("up_to_date", "已经更新", ""),
        ),
        patch(
            "core.modules.data_manager.DataManager.get_instance",
            return_value=dm,
        ),
        patch.object(
            DataSourceManager,
            "builtin_source_keys",
            staticmethod(lambda: frozenset({"stock_klines"})),
        ),
    ):
        keys = mgr.sources_needing_renew()

    assert keys == []


def test_one_click_skips_custom_sources_even_when_stale():
    from core.modules.data_source import DataSourceManager

    enabled = {
        "stock_klines": {"is_enabled": True, "weight": 95},
        "my_custom_feed": {"is_enabled": True, "weight": 10},
        "adj_factor_event": {"is_enabled": True, "weight": 90},
    }
    mappings = MagicMock()
    mappings.get_enabled.return_value = enabled
    cfg = object()
    dm = SimpleNamespace(_initialized=True)

    def fake_status(*, source_key, config, mappings, data_manager):
        return "needs_update", "需要更新", ""

    mgr = DataSourceManager()
    with (
        patch.object(mgr, "_flush_cache"),
        patch.object(mgr, "_discover_mappings", return_value=mappings),
        patch.object(mgr, "_discover_config", return_value=cfg),
        patch.object(mgr, "evaluate_update_status", side_effect=fake_status),
        patch(
            "core.modules.data_manager.DataManager.get_instance",
            return_value=dm,
        ),
        patch.object(
            DataSourceManager,
            "builtin_source_keys",
            staticmethod(lambda: frozenset({"stock_klines", "adj_factor_event"})),
        ),
    ):
        keys = mgr.sources_needing_renew()

    assert "my_custom_feed" not in keys
    assert "adj_factor_event" in keys
    assert "stock_klines" in keys
