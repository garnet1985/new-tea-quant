"""NTQ 官网客户端。仅在模块启用时登记 trace 发送端。"""

from .gate import MODULE_NAME, is_enabled
from .ntq_external import register_trace_endpoint, site_urls

if is_enabled():
    register_trace_endpoint()

__all__ = [
    "MODULE_NAME",
    "is_enabled",
    "register_trace_endpoint",
    "site_urls",
]
