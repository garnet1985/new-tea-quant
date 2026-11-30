"""
DataService - 跨 service 协调器

职责：
1. 管理各个子 Service（stock, calendar, index, db_cache, backup_restore）
2. 统一访问入口（通过 data_mgr.stock / data_mgr.calendar 等）

macro / sw 业务行读已上交 data_contract（Prune 二轮删除对应 DM service）。
"""


class DataService:
    """
    DataService 主类，管理所有子 Service

    使用方式：
        data_service = DataService(data_manager)
        klines = data_service.stock.kline.load('000001.SZ')
        latest_date = data_service.calendar.get_latest_completed_trading_date()
    """

    def __init__(self, data_manager):
        """
        初始化 DataService

        Args:
            data_manager: DataManager 实例
        """
        self.data_manager = data_manager

        from .stock.stock_service import StockService
        from .calendar.calendar_service import CalendarService
        from .index.index_service import IndexService
        from .db_cache.db_cache_service import DbCacheService
        from .backup_and_restore.backup_and_restore_service import BackupAndRestoreService

        self.stock = StockService(data_manager)
        self.calendar = CalendarService(data_manager)
        self.index = IndexService(data_manager)
        self.db_cache = DbCacheService(data_manager)
        self.backup_restore = BackupAndRestoreService(data_manager)
