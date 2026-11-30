"""
股票数据服务（StockService）

职责：
1. 作为子服务入口（list / kline / tags）
2. 保留仍有调用的非通货原语（如 list.filter_ids）

已上交 / 已 prune：
- indicators / moneyflow / corporate_finance / st / load_info / query_status / load_with_latest_price
  → 业务行读走 data_contract；状态合并见 ``merge_status_tags_by_ids``
"""
from typing import Any
import logging

from .. import BaseDataService


logger = logging.getLogger(__name__)


class StockService(BaseDataService):
    """股票数据服务（统一入口）"""

    def __init__(self, data_manager: Any):
        """
        初始化股票数据服务

        Args:
            data_manager: DataManager 实例
        """
        super().__init__(data_manager)

        from .sub_services import (
            ListService,
            KlineService,
            TagDataService,
        )

        self.list = ListService(data_manager)
        self.kline = KlineService(data_manager)
        self.tags = TagDataService(data_manager)
