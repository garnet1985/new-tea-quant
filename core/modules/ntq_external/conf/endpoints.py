"""生产默认地址：只再导出 ``site_target`` 运行时函数与 ``DEFAULT_BASE_URL``。

改官网根地址 / 派生路径请改 ``site_target.py``（或 membership / env 覆盖），
勿在此再堆静态 path 字面量。
"""

from .site_target import (
    DEFAULT_BASE_URL,
    ai_base_url,
    base_url,
    contact_url,
    disclaimer_url,
    doc_url,
    docs_url,
    feedback_url,
    install_demo_meta_url,
    install_demo_url,
    license_url,
    member_profile_url,
    register_url,
    trace_url,
)

# 文档/测试可读的「未覆盖时」默认根；运行时仍用 base_url()。
OFFICIAL_BASE_URL = DEFAULT_BASE_URL

__all__ = [
    "OFFICIAL_BASE_URL",
    "DEFAULT_BASE_URL",
    "base_url",
    "ai_base_url",
    "member_profile_url",
    "install_demo_url",
    "install_demo_meta_url",
    "register_url",
    "feedback_url",
    "trace_url",
    "contact_url",
    "docs_url",
    "disclaimer_url",
    "license_url",
    "doc_url",
]
