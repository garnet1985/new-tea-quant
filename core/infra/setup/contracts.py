"""setup 公开类型与跨层常量（经 ``Setup.types`` 或本模块导入）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Literal

InstallProfileName = Literal["ui", "cli"]
CliInstallScope = Literal["full", "deps_only", "none"]
InstallEntry = Literal["ui", "cli"]
AppEntry = Literal["ui", "cli", "devcli"]

# 会员分卷 manifest 文件名（与官网 / 导出约定一致；供 setup 与 ntq_external 共用）
MEMBER_MANIFEST_NAME = "data_member_3y.manifest.json"

# 演示导出 / 样本名单分层抽样（export.config 与 cli sample_stock_list 共用）
TARGET_STOCK_COUNT = 300
SAMPLE_RANDOM_SEED = 20250525
MIN_PER_STRATUM = 1
LIST_STATUS_LABELS = {
    "L": "上市",
    "D": "退市",
    "P": "暂停上市",
}


@dataclass(frozen=True)
class StockUniverseRow:
    stock_id: str
    list_status: str
    board: str
    market: str


@dataclass
class SamplingReport:
    universe_size: int
    sample_size: int
    status_counts_universe: Dict[str, int]
    status_counts_sample: Dict[str, int]
    stratum_rows: List[Dict[str, Any]]


__all__ = [
    "AppEntry",
    "CliInstallScope",
    "InstallEntry",
    "InstallProfileName",
    "LIST_STATUS_LABELS",
    "MEMBER_MANIFEST_NAME",
    "MIN_PER_STRATUM",
    "SAMPLE_RANDOM_SEED",
    "SamplingReport",
    "StockUniverseRow",
    "TARGET_STOCK_COUNT",
]
