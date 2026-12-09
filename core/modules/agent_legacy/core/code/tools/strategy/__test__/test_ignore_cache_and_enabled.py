"""ignore_cache 解析与 set_strategy_enabled 参数闸。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.tools.strategy.background_run import (
    _ignore_cache_flag,
)
from core.modules.agent_legacy.core.code.tools.strategy.set_enabled import (
    set_strategy_enabled,
)


def test_ignore_cache_flag() -> None:
    assert _ignore_cache_flag({}) is False
    assert _ignore_cache_flag({"ignore_cache": True}) is True
    assert _ignore_cache_flag({"ignore_cache": "true"}) is True
    assert _ignore_cache_flag({"ignore_cache": "0"}) is False
    assert _ignore_cache_flag({"ignore_cache": False}) is False


def test_set_strategy_enabled_rejects_bad_args() -> None:
    assert set_strategy_enabled({"key": "x"}).get("ok") is False
    assert set_strategy_enabled({"key": "x", "is_enabled": "yes"}).get("ok") is False
    out = set_strategy_enabled({"key": "", "is_enabled": True})
    assert out.get("ok") is False


def test_check_scan_readiness_rejects_extra() -> None:
    from core.modules.agent_legacy.core.code.tools.strategy.check_scan_readiness import (
        check_scan_readiness,
    )

    assert check_scan_readiness({"foo": 1}).get("ok") is False
