"""StockAdjFactorEvents Loader — 直读 ``sys_data_adj_factor_events``。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


class StockAdjFactorEventsLoader(BaseDataContractLoader):
    """按股票加载 sys_data_adj_factor_events（事件序列）。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        sid = params.get("stock_id") or params.get("id") or params.get("entity_id")
        if not sid:
            raise ValueError(
                "加载 stock.adj_factor.eventlog 失败：缺少 stock_id（请在 params 中提供 stock_id/id/entity_id）"
            )
        sid = str(sid).strip()
        start = params.get("start")
        end = params.get("end")
        conditions = ["id = %s"]
        query_params: List[Any] = [sid]
        if start:
            conditions.append("event_date >= %s")
            query_params.append(str(start))
        if end:
            conditions.append("event_date <= %s")
            query_params.append(str(end))
        return list(
            system_table(BaseTableNames.ADJ_FACTOR_EVENTS.value).load(
                " AND ".join(conditions),
                tuple(query_params),
                order_by="event_date ASC",
            )
            or []
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        ids = [str(x).strip() for x in entity_ids if str(x).strip()]
        if not ids:
            return {}
        start = str(params.get("start")) if params.get("start") is not None else None
        end = str(params.get("end")) if params.get("end") is not None else None
        placeholders = ",".join(["%s"] * len(ids))
        conditions = [f"id IN ({placeholders})"]
        query_params: List[Any] = list(ids)
        if start:
            conditions.append("event_date >= %s")
            query_params.append(start)
        if end:
            conditions.append("event_date <= %s")
            query_params.append(end)
        all_rows = system_table(BaseTableNames.ADJ_FACTOR_EVENTS.value).load(
            " AND ".join(conditions),
            tuple(query_params),
            order_by="id ASC, event_date ASC",
        )
        result: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        for row in all_rows or []:
            sid = str(row.get("id") or "")
            if sid in result:
                result[sid].append(row)
        return result
