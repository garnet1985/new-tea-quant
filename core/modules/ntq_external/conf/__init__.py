"""对外通信配置。运行时地址一律走 ``site_target`` 函数。"""

from .site_target import (
    DEFAULT_BASE_URL,
    ai_base_url,
    base_url,
    contact_url,
    disclaimer_url,
    docs_url,
    feedback_url,
    license_url,
    register_url,
    trace_url,
)

__all__ = [
    "DEFAULT_BASE_URL",
    "base_url",
    "ai_base_url",
    "contact_url",
    "disclaimer_url",
    "docs_url",
    "feedback_url",
    "license_url",
    "register_url",
    "trace_url",
]
