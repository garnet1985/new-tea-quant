"""StockCorporateFinance Loader — 直读 ``sys_data_corporate_finance``。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.infra.utils import Utils
from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


def _prepare_ann_date_rows(rows: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """按 ``ann_date`` 升序，供 ``until`` PIT 前缀切片。"""
    prepared: List[Dict[str, Any]] = []
    for row in rows:
        ann_date = Utils.date.normalize(row.get("ann_date"), fmt=Utils.date.FMT_YYYYMMDD)
        if not ann_date:
            continue
        item = dict(row)
        item["ann_date"] = ann_date
        prepared.append(item)
    prepared.sort(key=lambda item: str(item["ann_date"]))
    return prepared


class StockCorporateFinanceLoader(BaseDataContractLoader):
    """按股票加载 sys_data_corporate_finance（季度序列）。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        sid = params.get("stock_id") or params.get("id") or params.get("entity_id")
        if not sid:
            raise ValueError(
                "加载 corporate finance 失败：缺少 stock_id（请在 params 中提供 stock_id/id/entity_id）"
            )
        sid = str(sid).strip()
        rows = system_table(BaseTableNames.CORPORATE_FINANCE.value).load(
            "id = %s AND quarter >= %s AND quarter <= %s",
            (sid, "0000Q1", "9999Q4"),
            order_by="quarter ASC",
        )
        return _prepare_ann_date_rows(rows or [])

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
            try:
                result[eid_str] = self.load(single_params)
            except Exception:
                result[eid_str] = []
        return result
