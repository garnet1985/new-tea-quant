"""个股资金流向服务（``sys_data_stock_moneyflow``）。"""

from __future__ import annotations

from .date_ranged_table_service import DateRangedTableService


class StockMoneyflowService(DateRangedTableService):
    """个股日频资金流向（Tushare moneyflow）。"""

    table_name = "sys_data_stock_moneyflow"
