"""tables 模块 const / constants 收口回归。"""

from __future__ import annotations

from core.tables.const import (
    ALL_ST_LEVELS,
    DEFAULT_MARKET,
    ST_LEVEL_ST,
    TIER_ST,
)
from core.tables.constants.schema_contract import REQUIRED_SCHEMA_KEYS


def test_st_levels_ssot():
    assert ST_LEVEL_ST == "ST"
    assert ST_LEVEL_ST in ALL_ST_LEVELS
    assert TIER_ST == "st"


def test_default_market():
    assert DEFAULT_MARKET == "SSE"


def test_schema_contract_keys():
    assert "name" in REQUIRED_SCHEMA_KEYS
    assert "kind" in REQUIRED_SCHEMA_KEYS