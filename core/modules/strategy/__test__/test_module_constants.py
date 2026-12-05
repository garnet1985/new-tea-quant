"""strategy 模块 constants 收口回归。"""

from __future__ import annotations

from core.modules.strategy.constants.artifacts import (
    ENTITY_IDS_FILE,
    RUNTIME_ENV_FILE,
    SCAN_SUMMARY_FILE,
)
from core.modules.strategy.constants.discovery import (
    STRATEGY_FILE_NAME,
    STRATEGY_SETTINGS_FILE_NAME,
)


def test_discovery_filenames():
    assert STRATEGY_FILE_NAME == "strategy.py"
    assert STRATEGY_SETTINGS_FILE_NAME == "settings.py"


def test_artifact_layout_literals():
    assert RUNTIME_ENV_FILE == "runtime_env.json"
    assert ENTITY_IDS_FILE == "entity_ids.txt"
    assert SCAN_SUMMARY_FILE == "scan_summary.json"