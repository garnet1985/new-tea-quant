"""日频估值/基本面指标服务（``sys_data_stock_indicators``）。"""

from __future__ import annotations

from core.modules.data_manager.base_tables import BaseTableNames

from .date_ranged_table_service import DateRangedTableService


class StockIndicatorsService(DateRangedTableService):
    """股票日频指标（PE/PB/市值等），与 K 线表分离。"""

    table_name = BaseTableNames.STOCK_INDICATORS.value
