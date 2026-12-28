"""Data contract BFF implementer."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from core.modules.data_contract import ContractIssuer


class DataContractImplementer:
    def lazy_load(self) -> "DataContractImplementer":
        return self

    def fetch_catalog_page(
        self, page: int, limit: int, *, force_reload: bool = False
    ) -> Tuple[List[Dict[str, Any]], int]:
        return ContractIssuer.fetch_ui_catalog_page(
            page, limit, force_reload=force_reload
        )

    def reload_catalog(self) -> Dict[str, Any]:
        total = ContractIssuer.reload()
        return {"total": int(total)}


impl = DataContractImplementer()
