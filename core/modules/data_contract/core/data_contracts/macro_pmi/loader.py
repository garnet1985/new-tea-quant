"""MacroPmi Loader — 直读 ``sys_data_pmi``。"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import load_macro_rows
from core.modules.data_manager.base_tables import BaseTableNames

_PMI_FIELDS = ("pmi", "pmi_l_scale", "pmi_m_scale", "pmi_s_scale")


class MacroPmiLoader(BaseDataContractLoader):
    """加载全局 sys_data_pmi（月度序列）。"""

    def load(
        self, params: Mapping[str, Any], context: Optional[Mapping[str, Any]] = None
    ) -> Any:
        return load_macro_rows(
            BaseTableNames.PMI.value, value_fields=_PMI_FIELDS
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> Mapping[str, Any]:
        data = self.load(params, context)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}
