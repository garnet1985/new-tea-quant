"""MacroGdp Loader — 直读 ``sys_data_gdp``。"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


class MacroGdpLoader(BaseDataContractLoader):
    """加载全局 sys_data_gdp（季度序列）。"""

    def load(
        self, params: Mapping[str, Any], context: Optional[Mapping[str, Any]] = None
    ) -> Any:
        return list(
            system_table(BaseTableNames.GDP.value).load(order_by="quarter ASC") or []
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> Mapping[str, Any]:
        data = self.load(params, context)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}
