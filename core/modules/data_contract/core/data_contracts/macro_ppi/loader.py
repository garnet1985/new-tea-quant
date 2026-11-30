"""MacroPpi Loader — 直读 ``sys_data_ppi``。"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import load_macro_rows
from core.modules.data_manager.base_tables import BaseTableNames

_PPI_FIELDS = ("ppi", "ppi_yoy", "ppi_mom")


class MacroPpiLoader(BaseDataContractLoader):
    """加载全局 sys_data_ppi（月度序列）。"""

    def load(
        self, params: Mapping[str, Any], context: Optional[Mapping[str, Any]] = None
    ) -> Any:
        return load_macro_rows(
            BaseTableNames.PPI.value, value_fields=_PPI_FIELDS
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> Mapping[str, Any]:
        data = self.load(params, context)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}
