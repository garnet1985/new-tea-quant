"""
指数数据服务（IndexService）

职责：
- 将 data.json ``benchmark_stock_index_list`` 同步进 ``sys_data_index_list``

业务行读（list / kline / weight）已上交 data_contract；本服务不再提供 load/save 行 API。
"""
from __future__ import annotations

from typing import Any, Dict, List
import logging

from .. import BaseDataService


logger = logging.getLogger(__name__)


class IndexService(BaseDataService):
    """指数列表配置同步（业务读走 ContractIssuer）。"""

    def __init__(self, data_manager: Any):
        super().__init__(data_manager)

    def sync_list_from_config(self) -> int:
        """
        将 data.json 中的 benchmark_stock_index_list upsert 到 sys_data_index_list。

        配置为权威来源；表供 DataContract 查询。
        """
        from core.infra.project_context import ProjectContext

        raw = ProjectContext.config.load_benchmark_stock_index_list()
        records: List[Dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            index_id = str(item.get("id") or "").strip()
            if not index_id:
                continue
            records.append(
                {
                    "id": index_id,
                    "name": item.get("name"),
                    "description": item.get("description"),
                    "type": item.get("type") or "stock",
                }
            )
        index_list_model = self.data_manager.get_table("sys_data_index_list")
        if not index_list_model:
            logger.warning("sys_data_index_list 未注册，跳过指数列表同步")
            return 0
        if not records:
            logger.warning("benchmark_stock_index_list 为空，跳过指数列表同步")
            return 0
        affected = index_list_model.save_records(records)
        logger.info("sys_data_index_list 已从配置同步 %s 条（upsert）", affected)
        return affected
