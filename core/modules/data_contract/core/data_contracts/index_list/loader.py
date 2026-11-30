"""IndexList Loader — 直读 ``sys_data_index_list``（可读前按配置 sync）。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames

logger = logging.getLogger(__name__)


def _sync_index_list_from_config() -> int:
    """将 data.json ``benchmark_stock_index_list`` upsert 进表（与旧 IndexService 行为对齐）。"""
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
    model = system_table(BaseTableNames.INDEX_LIST.value)
    if not model:
        logger.warning("sys_data_index_list 未注册，跳过指数列表同步")
        return 0
    if not records:
        logger.warning("benchmark_stock_index_list 为空，跳过指数列表同步")
        return 0
    affected = model.save_records(records)
    logger.info("sys_data_index_list 已从配置同步 %s 条（upsert）", affected)
    return affected


class IndexListLoader(BaseDataContractLoader):
    """加载全局 sys_data_index_list。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        sync = params.get("sync_from_config", True)
        if sync:
            _sync_index_list_from_config()
        order_by = str(params.get("order_by", "id"))
        model = system_table(BaseTableNames.INDEX_LIST.value)
        if not model:
            return []
        return list(model.load("1=1", order_by=f"{order_by} ASC") or [])

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        data = self.load(params)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}
