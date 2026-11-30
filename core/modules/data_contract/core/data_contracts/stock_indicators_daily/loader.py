"""StockIndicatorsDaily Loader — 直读 ``sys_data_stock_indicators``。"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from core.infra.utils import Utils
from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import (
    load_stock_date_range,
    load_stock_date_range_batch,
)
from core.modules.data_manager.base_tables import BaseTableNames


class StockIndicatorsDailyLoader(BaseDataContractLoader):
    """按股票加载 ``sys_data_stock_indicators`` 日频序列。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        sid = params.get("stock_id") or params.get("id") or params.get("entity_id")
        if not sid:
            raise ValueError(
                "加载 stock.indicators.daily 失败：缺少 stock_id（请在 params 中提供 stock_id/id/entity_id）"
            )
        sid = str(sid).strip()
        start = (
            Utils.date.normalize_str(params.get("start"))
            if params.get("start") is not None
            else None
        )
        end = (
            Utils.date.normalize_str(params.get("end"))
            if params.get("end") is not None
            else None
        )
        return load_stock_date_range(
            BaseTableNames.STOCK_INDICATORS.value,
            sid,
            start_date=start,
            end_date=end,
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        ids = [str(x).strip() for x in entity_ids if str(x).strip()]
        if not ids:
            return {}
        start = (
            Utils.date.normalize_str(params.get("start"))
            if params.get("start") is not None
            else None
        )
        end = (
            Utils.date.normalize_str(params.get("end"))
            if params.get("end") is not None
            else None
        )
        return load_stock_date_range_batch(
            BaseTableNames.STOCK_INDICATORS.value,
            ids,
            start_date=start,
            end_date=end,
        )
