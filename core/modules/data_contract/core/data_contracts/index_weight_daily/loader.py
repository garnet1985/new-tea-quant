"""IndexWeightDaily Loader — 直读 ``sys_data_index_weight``。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


class IndexWeightDailyLoader(BaseDataContractLoader):
    """按指数加载 sys_data_index_weight（日度权重序列）。"""

    def load(
        self, params: Mapping[str, Any], context: Optional[Mapping[str, Any]] = None
    ) -> Any:
        index_id = self.extract_entity_id(
            params,
            context,
            param_keys=("index_id", "id"),
            context_keys=("index_id", "id", "entity_id"),
            error_msg="加载 index.weight.daily 失败：缺少 index_id（请在 context 中提供）",
        )
        start = params.get("start")
        end = params.get("end")
        conditions = ["id = %s"]
        query_params: List[Any] = [index_id]
        if start:
            conditions.append("date >= %s")
            query_params.append(str(start))
        if end:
            conditions.append("date <= %s")
            query_params.append(str(end))
        return list(
            system_table(BaseTableNames.INDEX_WEIGHT.value).load(
                " AND ".join(conditions),
                tuple(query_params),
                order_by="date ASC, stock_id ASC",
            )
            or []
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> Mapping[str, Any]:
        result: Dict[str, Any] = {}
        for eid in entity_ids:
            eid_str = str(eid).strip()
            if not eid_str:
                continue
            ctx = dict(context or {})
            ctx["entity_id"] = eid_str
            ctx["index_id"] = eid_str
            ctx["id"] = eid_str
            try:
                result[eid_str] = self.load(params, ctx)
            except Exception:
                result[eid_str] = []
        return result
