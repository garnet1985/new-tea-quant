"""
sys_data_stock_klines 表 Model
"""
from typing import List, Dict, Any, Optional, Sequence
from core.infra.db.contracts import DbBaseModel

from core.tables.stock.stock_klines.schema import schema as _schema


class DataStockKlinesModel(DbBaseModel):
    """股票 K 线表 Model（表名 sys_data_stock_klines，含 daily/weekly/monthly）"""

    def __init__(self, db=None):
        super().__init__(_schema["name"], db)

    def load_by_date(self, date: str) -> List[Dict[str, Any]]:
        """查询指定日期的所有 K 线（所有股票、所有周期）"""
        return self.load("date = %s", (date,), order_by="id ASC, term ASC")

    def load_by_stock(self, stock_id: str, term: Optional[str] = None) -> List[Dict[str, Any]]:
        """查询指定股票 K 线；term 为空则查全部周期"""
        if term:
            return self.load("id = %s AND term = %s", (stock_id, term), order_by="date ASC")
        return self.load("id = %s", (stock_id,), order_by="term ASC, date ASC")

    def load_by_date_range(
        self, stock_id: str, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """查询指定日期范围日 K 线"""
        return self.load(
            "id = %s AND date BETWEEN %s AND %s",
            (stock_id, start_date, end_date),
            order_by="date ASC",
        )

    def load_latest(self, stock_id: str) -> Optional[Dict[str, Any]]:
        """查询股票最新日 K 线"""
        return self.load_one("id = %s", (stock_id,), order_by="date DESC")

    def load_latest_date(self, term: str = "daily", as_of: str = "") -> str:
        """
        查询 **全市场** 指定周期的最新 K 线日期（YYYYMMDD）。

        ``as_of`` 给出时，只取不晚于该日的最大日期。
        行情入库进度锚点；交易日截止请用 ``sys_data_trade_calendar`` / ``CalendarService``。
        """
        t = str(term or "").strip() or "daily"
        cap = str(as_of or "").strip()
        if cap:
            sql = """
                SELECT MAX(date) AS max_date
                FROM sys_data_stock_klines
                WHERE term = %s AND date <= %s
            """
            params: tuple = (t, cap)
        else:
            sql = """
                SELECT MAX(date) AS max_date
                FROM sys_data_stock_klines
                WHERE term = %s
            """
            params = (t,)
        rows = self.db.execute_sync_query(sql, params) or []
        if not rows:
            return ""
        return str(rows[0].get("max_date") or "").strip()

    def load_earliest_date(
        self,
        term: str = "daily",
        stock_ids: Optional[Sequence[str]] = None,
    ) -> str:
        """
        查询指定周期最早 K 线日期（YYYYMMDD）。

        ``stock_ids`` 为空或未传：全市场该周期 MIN(date)。
        传入股票列表：仅在这些样本内取 MIN(date)，用于未配置 sampling.start_date 时的回测下界。
        """
        t = str(term or "").strip() or "daily"
        ids = [str(s).strip() for s in (stock_ids or []) if str(s).strip()]
        if ids:
            placeholders = ",".join(["%s"] * len(ids))
            sql = f"""
                SELECT MIN(date) AS min_date
                FROM sys_data_stock_klines
                WHERE term = %s AND id IN ({placeholders})
            """
            params: tuple = (t, *ids)
        else:
            sql = """
                SELECT MIN(date) AS min_date
                FROM sys_data_stock_klines
                WHERE term = %s
            """
            params = (t,)
        rows = self.db.execute_sync_query(sql, params) or []
        if not rows:
            return ""
        return str(rows[0].get("min_date") or "").strip()

    def save_klines(self, klines: List[Dict[str, Any]]) -> int:
        """批量保存 K 线（按 id+term+date 去重）"""
        return self.upsert_many(klines, unique_keys=["id", "term", "date"])
