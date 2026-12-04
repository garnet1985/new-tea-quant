"""Trace 引擎的默认值。上报地址不在这里。

地址由外部模块登记。运行时覆盖（优先级从高到低）::

1. 环境变量 ``NTQ_TRACE_ENDPOINT`` / ``NTQ_TRACE_TIMEOUT`` 等
2. ``userspace/system/config/trace.json``（可选，仅 tunables，不含同意开关）
3. 已登记的发送端；没有登记就不发送

同意开关仍只走 ``trace_consent.json`` + ``NTQ_TRACE_ENABLED`` / ``NTQ_TRACE_SKIP``。
安装事件是否跳过同意，由登记发送端时的标志决定。
"""

from __future__ import annotations

from typing import Any, Dict

from core.infra.trace.conf import defaults as load_conf_defaults
from core.infra.trace.constants import USERSPACE_OVERRIDE_KEYS

_CONF = load_conf_defaults()


class TraceDefaults:
    """内置 tunables 默认；上报地址由发送端登记，勿在此硬编码。"""

    TIMEOUT_SEC: float = float(_CONF["timeout_sec"])
    QUEUE_MAX: int = int(_CONF["queue_max"])
    EXTREME_DEPTH: int = int(_CONF["extreme_depth"])
    MAX_ATTEMPTS: int = int(_CONF["max_attempts"])
    BODY_MAX_BYTES: int = int(_CONF["body_max_bytes"])
    BFF_DRAIN_INTERVAL_SEC: int = int(_CONF["bff_drain_interval_sec"])

    USERSPACE_OVERRIDE_KEYS = USERSPACE_OVERRIDE_KEYS

    @classmethod
    def as_dict(cls) -> Dict[str, Any]:
        base = load_conf_defaults()
        return {
            "timeout_sec": float(base["timeout_sec"]),
            "queue_max": int(base["queue_max"]),
            "extreme_depth": int(base["extreme_depth"]),
            "max_attempts": int(base["max_attempts"]),
            "body_max_bytes": int(base["body_max_bytes"]),
            "bff_drain_interval_sec": int(base["bff_drain_interval_sec"]),
        }


__all__ = ["TraceDefaults"]