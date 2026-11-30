"""setup 公开类型与跨层常量（经 ``Setup.types`` 或本模块导入）。"""
from __future__ import annotations

from typing import Literal

InstallProfileName = Literal["ui", "cli"]
CliInstallScope = Literal["full", "deps_only", "none"]
InstallEntry = Literal["ui", "cli"]
AppEntry = Literal["ui", "cli", "devcli"]

# 会员分卷 manifest 文件名（与官网 / 导出约定一致；供 setup 与 ntq_external 共用）
MEMBER_MANIFEST_NAME = "data_member_3y.manifest.json"

__all__ = [
    "AppEntry",
    "CliInstallScope",
    "InstallEntry",
    "InstallProfileName",
    "MEMBER_MANIFEST_NAME",
]
