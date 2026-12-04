"""Shared database config defaults (app settings + setup wizard)."""

from __future__ import annotations

from typing import Dict

from core.infra.project_context.conf import defaults as pc_defaults
from core.infra.project_context.const import DUCKDB_DOMAIN_FILES, SUPPORTED_DB_TYPES


def _load_default_duckdb_domains() -> Dict[str, Dict[str, str]]:
    block = pc_defaults().get("duckdb_domains")
    if not isinstance(block, dict) or not block:
        raise ValueError("project_context conf duckdb_domains must be a non-empty mapping")
    out: Dict[str, Dict[str, str]] = {}
    for domain, spec in block.items():
        if not isinstance(spec, dict):
            continue
        db_path = spec.get("db_path")
        if isinstance(db_path, str) and db_path.strip():
            out[str(domain)] = {"db_path": db_path.strip()}
    if not out:
        raise ValueError("project_context conf duckdb_domains has no valid db_path entries")
    return out


# Relative paths under userspace system DB directory.
DEFAULT_DUCKDB_DOMAINS: Dict[str, Dict[str, str]] = _load_default_duckdb_domains()

__all__ = ["DEFAULT_DUCKDB_DOMAINS", "DUCKDB_DOMAIN_FILES", "SUPPORTED_DB_TYPES"]