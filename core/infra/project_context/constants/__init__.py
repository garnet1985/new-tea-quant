"""模块内部常量（非用户 prefs；跨模块请用根 const.py）。"""

from __future__ import annotations

ENV_NEW_TEA_QUANT_USERSPACE_ROOT = "NEW_TEA_QUANT_USERSPACE_ROOT"
ENV_NTQ_USERSPACE_ROOT = "NTQ_USERSPACE_ROOT"

PROJECT_ROOT_MARKERS = (
    ".git",
    "pyproject.toml",
    "setup.py",
    "requirements.txt",
    "start.py",
)

__all__ = [
    "ENV_NEW_TEA_QUANT_USERSPACE_ROOT",
    "ENV_NTQ_USERSPACE_ROOT",
    "PROJECT_ROOT_MARKERS",
]
