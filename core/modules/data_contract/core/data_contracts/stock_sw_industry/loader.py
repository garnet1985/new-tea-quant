"""股票申万行业 Loader — 直读 map + industry 名。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


def _industry_names() -> Dict[str, str]:
    model = system_table(BaseTableNames.SW_INDUSTRY.value)
    if not model:
        return {}
    rows = model.load("1=1") or []
    return {
        str(row.get("id")): str(row.get("name") or "")
        for row in rows
        if row.get("id")
    }


def _with_names(row: Mapping[str, Any], names: Mapping[str, str]) -> Dict[str, Any]:
    l1 = str(row.get("l1_code") or "")
    l2 = str(row.get("l2_code") or "")
    l3 = str(row.get("l3_code") or "")
    return {
        "stock_id": row.get("stock_id"),
        "l1_code": l1,
        "l1_name": names.get(l1, ""),
        "l2_code": l2,
        "l2_name": names.get(l2, ""),
        "l3_code": l3,
        "l3_name": names.get(l3, ""),
        "in_date": row.get("in_date") or "",
    }


class StockSwIndustryLoader(BaseDataContractLoader):
    """按股票加载当前申万一、二、三级。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        stock_id = params.get("stock_id") or params.get("id") or params.get("entity_id")
        if not stock_id:
            raise ValueError("加载 stock.sw_industry 失败：缺少 stock_id")
        grouped = self.load_batch([str(stock_id).strip()], params)
        return grouped.get(str(stock_id).strip(), [])

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        ids = [str(eid).strip() for eid in entity_ids if str(eid).strip()]
        result: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        if not ids:
            return result
        map_model = system_table(BaseTableNames.MAP_SW_STOCK_INDUSTRY.value)
        if not map_model:
            return result
        placeholders = ",".join(["%s"] * len(ids))
        rows = map_model.load(
            f"stock_id IN ({placeholders})",
            tuple(ids),
        ) or []
        names = _industry_names()
        for row in rows:
            sid = str(row.get("stock_id") or "").strip()
            if sid in result:
                result[sid] = [_with_names(row, names)]
        return result
