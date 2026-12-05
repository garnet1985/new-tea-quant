"""对外常量 / 枚举（跨模块只经此处或 contracts 再导出）。"""

from __future__ import annotations

FMT_YYYYMMDD = "%Y%m%d"
FMT_YYYY_MM_DD = "%Y-%m-%d"
FMT_YYYYMM = "%Y%m"
FMT_YYYYQ = "%YQ%q"
FMT_DATETIME = "%Y-%m-%d %H:%M:%S"

PERIOD_DAY = "day"
PERIOD_WEEK = "week"
PERIOD_MONTH = "month"
PERIOD_QUARTER = "quarter"
PERIOD_YEAR = "year"

DEFAULT_FORMAT = FMT_YYYYMMDD
QUERY_DATE_RANGE_MAX = "20991231"

__all__ = [
    "DEFAULT_FORMAT",
    "FMT_DATETIME",
    "FMT_YYYYMM",
    "FMT_YYYYMMDD",
    "FMT_YYYYQ",
    "FMT_YYYY_MM_DD",
    "PERIOD_DAY",
    "PERIOD_MONTH",
    "PERIOD_QUARTER",
    "PERIOD_WEEK",
    "PERIOD_YEAR",
    "QUERY_DATE_RANGE_MAX",
]
