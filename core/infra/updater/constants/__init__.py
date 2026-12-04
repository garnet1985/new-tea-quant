"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

REMOTE_REPO = (
    "https://gitee.com/garnet/new-tea-quant",
    "https://github.com/garnet1985/new-tea-quant",
)
VERSION_FILE = "core/system.json"
UPDATE_PLAN_FILE = "update_plan.json"
SUPPORTED_PLAN_SCHEMA_VERSIONS = frozenset({1, 2})
DEFAULT_REMOTE_REF = "master"
PIPELINE_STEP_TOTAL = 15

PRE_MIRROR_CORE_TABLE_SCHEMAS_FILE = "pre_mirror_core_table_schemas.json"

DEFAULT_SITE_BASE_URL = "https://www.new-tea.cn"
RELEASE_LATEST_PATH = "/api/v1/ntq-release/latest"

UPGRADE_SESSION_FILE = "upgrade_session.json"
UPGRADE_MARKER_FILE = "upgrade_marker.json"

ENV_UPDATE_CHECK_TIMEOUT = "NTQ_UPDATE_CHECK_TIMEOUT"
ENV_UPDATE_ZIP_TIMEOUT = "NTQ_UPDATE_ZIP_TIMEOUT"

__all__ = [
    "DEFAULT_REMOTE_REF",
    "DEFAULT_SITE_BASE_URL",
    "ENV_UPDATE_CHECK_TIMEOUT",
    "ENV_UPDATE_ZIP_TIMEOUT",
    "PIPELINE_STEP_TOTAL",
    "PRE_MIRROR_CORE_TABLE_SCHEMAS_FILE",
    "RELEASE_LATEST_PATH",
    "REMOTE_REPO",
    "SUPPORTED_PLAN_SCHEMA_VERSIONS",
    "UPDATE_PLAN_FILE",
    "UPGRADE_MARKER_FILE",
    "UPGRADE_SESSION_FILE",
    "VERSION_FILE",
]