"""申万行业分类 Loader — 直读表。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames

# 申万 A 指不在分类树里，但日线表把它和一级行业放在一起。
SW_A_SHARE_ID = "801003.SI"
SW_A_SHARE_NAME = "申万A指"


class SwIndustryLoader(BaseDataContractLoader):
    """加载 sys_data_sw_industry 全部分类。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        model = system_table(BaseTableNames.SW_INDUSTRY.value)
        if not model:
            return []
        return list(model.load("1=1", order_by="level ASC, industry_code ASC") or [])

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        data = self.load(params)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}


class SwIndustryListLoader(BaseDataContractLoader):
    """加载有日线的申万实体列表。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        model = system_table(BaseTableNames.SW_INDUSTRY.value)
        rows: List[Dict[str, Any]] = []
        if model:
            rows = list(model.load("level = %s", ("L1",), order_by="id ASC") or [])
        out: List[Dict[str, Any]] = []
        seen = set()
        for row in rows:
            eid = str(row.get("id") or "").strip()
            if not eid or eid in seen:
                continue
            seen.add(eid)
            out.append(row)
        if SW_A_SHARE_ID not in seen:
            out.append(
                {
                    "id": SW_A_SHARE_ID,
                    "industry_code": "",
                    "name": SW_A_SHARE_NAME,
                    "level": "",
                    "parent_code": "",
                    "is_pub": 1,
                    "src": "SW2021",
                }
            )
        return out

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        data = self.load(params)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}
