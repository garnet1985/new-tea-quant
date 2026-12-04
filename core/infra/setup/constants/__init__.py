"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

SETUP_DB_TYPES = ("duckdb", "postgresql", "mysql")
CONFLICT_POLICIES = ("skip", "overwrite")
DEFAULT_DB_PORTS = {"postgresql": 5432, "mysql": 3306}

INSTALL_ID = "install"
IMPORT_ID = "import"
DOWNLOAD_STEP = "download"
PREPARE_STEP = "prepare"

PACKAGE_FETCHER_ENV = "NTQ_SETUP_PACKAGE_FETCHER"
DATA_SESSION_ENV = "NTQ_SETUP_DATA_SESSION"

LICENSE_REVISION = "1"
LICENSE_ACCEPTANCE_ENV = "NTQ_ACCEPT_LICENSE"
LICENSE_ACCEPTANCE_FILENAME = "license_acceptance.json"

__all__ = [
    "CONFLICT_POLICIES",
    "DATA_SESSION_ENV",
    "DEFAULT_DB_PORTS",
    "DOWNLOAD_STEP",
    "IMPORT_ID",
    "INSTALL_ID",
    "LICENSE_ACCEPTANCE_ENV",
    "LICENSE_ACCEPTANCE_FILENAME",
    "LICENSE_REVISION",
    "PACKAGE_FETCHER_ENV",
    "PREPARE_STEP",
    "SETUP_DB_TYPES",
]