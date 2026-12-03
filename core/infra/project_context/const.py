"""对外常量 / 枚举（跨模块只经此处或 contracts 再导出）。"""

from __future__ import annotations

DUCKDB_DOMAIN_FILES = ("data.duckdb", "tag.duckdb", "strategy.duckdb")
SUPPORTED_DB_TYPES = ("postgresql", "mysql", "duckdb")
DATA_PACKAGE_KINDS = ("demo", "member", "full")
MEMBERSHIP_TOKEN_FILE_NAME = "membership_token.txt"

__all__ = [
    "DATA_PACKAGE_KINDS",
    "DUCKDB_DOMAIN_FILES",
    "MEMBERSHIP_TOKEN_FILE_NAME",
    "SUPPORTED_DB_TYPES",
]
