"""市场 JSON 加载路径常量。"""

from __future__ import annotations

from pathlib import Path

MARKETS_DIR = Path(__file__).resolve().parent.parent / "markets"
MARKETS_DISCOVERY_DOMAIN = "markets"

__all__ = ["MARKETS_DIR", "MARKETS_DISCOVERY_DOMAIN"]