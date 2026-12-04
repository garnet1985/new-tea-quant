#!/usr/bin/env python3
"""加载 core ∪ userspace 市场规则 JSON。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.modules.market_rules.constants.loader import MARKETS_DIR, MARKETS_DISCOVERY_DOMAIN
from core.modules.market_rules.core.merge import merge_market_rules_dicts

logger = logging.getLogger(__name__)


def core_markets_dir() -> Path:
    return MARKETS_DIR


def userspace_markets_dir() -> Optional[Path]:
    try:
        from core.infra.project_context.core.path_manager import PathManager

        return PathManager.get_user_config_root() / MARKETS_DISCOVERY_DOMAIN
    except Exception as exc:  # noqa: BLE001 — 无项目上下文时仅用 core
        logger.debug("userspace markets path unavailable: %s", exc)
        return None


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid market rules JSON: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Market rules JSON must be an object: {path}")
    return data


def discover_market_ids() -> List[str]:
    """core 包内 ∪ userspace/markets 的 id 并集（排序）。"""
    ids: set[str] = set()
    if MARKETS_DIR.is_dir():
        for p in MARKETS_DIR.glob("*.json"):
            ids.add(p.stem)
    user_dir = userspace_markets_dir()
    if user_dir is not None and user_dir.is_dir():
        for p in user_dir.glob("*.json"):
            ids.add(p.stem)
    return sorted(ids)


def resolve_sources(market_id: str) -> Tuple[bool, bool]:
    """返回 (has_core, has_userspace)。"""
    mid = str(market_id or "").strip()
    core = (MARKETS_DIR / f"{mid}.json").is_file()
    user_dir = userspace_markets_dir()
    user = bool(user_dir and (user_dir / f"{mid}.json").is_file())
    return core, user


def source_label(market_id: str) -> str:
    core, user = resolve_sources(market_id)
    if core and user:
        return "merged"
    if user:
        return "userspace"
    if core:
        return "core"
    return "missing"


def load_market_config(market_id: str) -> Dict[str, Any]:
    """加载并合并配置；两侧皆无则 ValueError。"""
    mid = str(market_id or "").strip()
    if not mid:
        raise ValueError("market_id is required")

    core = _read_json(MARKETS_DIR / f"{mid}.json")
    user_dir = userspace_markets_dir()
    user = _read_json(user_dir / f"{mid}.json") if user_dir else None

    if core is None and user is None:
        raise ValueError(f"Unknown market_id: {mid}")

    if core is None:
        merged = merge_market_rules_dicts({}, user or {})
    elif user is None:
        merged = merge_market_rules_dicts(core, {})
    else:
        merged = merge_market_rules_dicts(core, user)

    merged.setdefault("market_id", mid)
    return merged


__all__ = [
    "core_markets_dir",
    "userspace_markets_dir",
    "discover_market_ids",
    "resolve_sources",
    "source_label",
    "load_market_config",
]
