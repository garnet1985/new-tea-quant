"""IndexKlineDaily Loader — 直读 ``sys_data_index_klines``。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


class IndexKlineDailyLoader(BaseDataContractLoader):
    """按指数加载 sys_data_index_klines（日线序列）。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        index_id = params.get("index_id") or params.get("id") or params.get("entity_id")
        if not index_id:
            raise ValueError(
                "加载 index.kline.daily 失败：缺少 index_id（请在 params 中提供 index_id/id/entity_id）"
            )
        index_id = str(index_id).strip()
        start = params.get("start")
        end = params.get("end")
        conditions = ["id = %s", "term = %s"]
        query_params: List[Any] = [index_id, "daily"]
        if start:
            conditions.append("date >= %s")
            query_params.append(str(start))
        if end:
            conditions.append("date <= %s")
            query_params.append(str(end))
        return list(
            system_table(BaseTableNames.INDEX_KLINES.value).load(
                " AND ".join(conditions),
                tuple(query_params),
                order_by="date ASC, term ASC",
            )
            or []
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        result: Dict[str, Any] = {}
        for eid in entity_ids:
            eid_str = str(eid).strip()
            if not eid_str:
                continue
            single_params = self.build_batch_load_params(eid_str, params)
            single_params["index_id"] = eid_str
            try:
                result[eid_str] = self.load(single_params)
            except Exception:
                result[eid_str] = []
        return result
