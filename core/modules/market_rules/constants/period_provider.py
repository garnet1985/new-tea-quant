"""默认 period_provider 契约键与配置项。"""

from __future__ import annotations

from core.modules.market_rules.conf import defaults as load_conf_defaults

_CONF = load_conf_defaults()
_period = _CONF.get("period_provider") or {}

IPO_DATA_KEYS = frozenset({"stock.ipo_no_limit_periods"})
HALT_DATA_KEYS = frozenset({"stock.halt_periods"})
DEFAULT_IPO_OPEN_DAYS: int = int(_period.get("default_ipo_open_days", 5))

__all__ = [
    "DEFAULT_IPO_OPEN_DAYS",
    "HALT_DATA_KEYS",
    "IPO_DATA_KEYS",
]