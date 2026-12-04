"""tables 对外常量 / 枚举（跨模块只经此处）。"""

from __future__ import annotations

DEFAULT_MARKET = "SSE"

ST_LEVEL_STAR_ST = "STAR_ST"
ST_LEVEL_S_STAR_ST = "S_STAR_ST"
ST_LEVEL_SST = "SST"
ST_LEVEL_ST = "ST"

ALL_ST_LEVELS = (
    ST_LEVEL_STAR_ST,
    ST_LEVEL_S_STAR_ST,
    ST_LEVEL_SST,
    ST_LEVEL_ST,
)

TIER_ST = "st"
TIER_STAR_ST = "star_st"
TAG_DELISTED = "delisted"

__all__ = [
    "ALL_ST_LEVELS",
    "DEFAULT_MARKET",
    "ST_LEVEL_SST",
    "ST_LEVEL_S_STAR_ST",
    "ST_LEVEL_STAR_ST",
    "ST_LEVEL_ST",
    "TAG_DELISTED",
    "TIER_STAR_ST",
    "TIER_ST",
]