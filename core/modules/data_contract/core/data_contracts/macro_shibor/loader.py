"""MacroShibor Loader — 直读 ``sys_data_shibor``。"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames


class MacroShiborLoader(BaseDataContractLoader):
    """加载全局 sys_data_shibor（日度利率）。"""

    def load(
        self, params: Mapping[str, Any], context: Optional[Mapping[str, Any]] = None
    ) -> Any:
        return list(
            system_table(BaseTableNames.SHIBOR.value).load(order_by="date ASC") or []
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> Mapping[str, Any]:
        data = self.load(params, context)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}
