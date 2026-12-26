"""NTQ 官网客户端。装配入口 ``activate()``（由 ModuleManager 在启动时调用）。"""

from .gate import MODULE_NAME, is_enabled
from .ntq_external import register_trace_endpoint, site_urls


def activate() -> None:
    """启用时登记 trace 发送端；关闭则 noop。"""
    if is_enabled():
        register_trace_endpoint()


__all__ = [
    "MODULE_NAME",
    "is_enabled",
    "activate",
    "register_trace_endpoint",
    "site_urls",
]
