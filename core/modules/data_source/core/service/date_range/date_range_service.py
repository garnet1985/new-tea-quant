"""
DateRangeService - 基于 renew 配置计算 last_update_map 与实体日期范围。

委托 ``date_range_helper`` / ``RenewCommonHelper``；为 Handler 提供统一入口。
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from core.modules.data_source.core.service.date_range import date_range_helper as drh


def needs_renew_work(
    context: Dict[str, Any],
    *,
    source_key: str,
) -> bool:
    """上次更新还在这个源声明的步长里，就不用更新。"""
    from core.modules.data_source.core.service.renew_check import source_is_due

    return source_is_due(context, source_key)


class DateRangeService:
    """统一的日期范围计算服务（Phase 1 + Phase 2）。"""

    def compute_last_update_map(self, context: Dict[str, Any]) -> Dict[str, Optional[str]]:
        """Phase 1：获取实体原始 last_update 映射（不考虑 renew_mode）。"""
        return drh.compute_last_update_map(context)

    def compute_entity_date_ranges(
        self,
        context: Dict[str, Any],
        last_update_map: Dict[str, Optional[str]],
    ) -> Dict[str, Tuple[str, str]]:
        """Phase 2：基于 last_update + renew_mode 计算抓取窗。"""
        return drh.compute_entity_date_ranges(context, last_update_map)
