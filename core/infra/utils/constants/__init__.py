"""模块内部常量（非用户 prefs；跨模块日期/周期请用根 const.py）。"""

from __future__ import annotations

ENV_USE_CHINA_MIRROR = "USE_CHINA_MIRROR"
ENV_NTQ_PIP_NO_CACHE = "NTQ_PIP_NO_CACHE"

CHINA_PIP_INDEXES: tuple[tuple[str, str, str], ...] = (
    ("https://pypi.mirrors.ustc.edu.cn/simple", "pypi.mirrors.ustc.edu.cn", "中科大"),
    ("https://pypi.tuna.tsinghua.edu.cn/simple", "pypi.tuna.tsinghua.edu.cn", "清华"),
    ("https://mirrors.aliyun.com/pypi/simple", "mirrors.aliyun.com", "阿里云"),
)
PYPI_MIRROR = CHINA_PIP_INDEXES[0][0]
PYPI_MIRROR_HOST = CHINA_PIP_INDEXES[0][1]
PYPI_PROBE_URL = "https://pypi.org/simple/pip/"
NPM_MIRROR = "https://registry.npmmirror.com"
NPM_OFFICIAL = "https://registry.npmjs.org"

__all__ = [
    "CHINA_PIP_INDEXES",
    "ENV_NTQ_PIP_NO_CACHE",
    "ENV_USE_CHINA_MIRROR",
    "NPM_MIRROR",
    "NPM_OFFICIAL",
    "PYPI_MIRROR",
    "PYPI_MIRROR_HOST",
    "PYPI_PROBE_URL",
]
