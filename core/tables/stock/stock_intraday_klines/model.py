"""sys_data_stock_intraday_klines 表 Model。"""

from typing import Any, Dict, List, Optional

from core.infra.db.contracts import DbBaseModel

from core.tables.stock.stock_intraday_klines.schema import schema as _schema


class StockIntradayKlinesModel(DbBaseModel):
    """股票亚日 K 线 Model。"""

    def __init__(self, db=None):
        super().__init__(_schema["name"], db)

    def load_range(
        self,
        stock_id: str,
        *,
        term: str = "1h",
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        cond = ["id = %s", "term = %s"]
        params: list[Any] = [stock_id, term]
        if start:
            cond.append("bar_time >= %s")
            params.append(start)
        if end:
            cond.append("bar_time <= %s")
            params.append(end)
        return self.load(
            " AND ".join(cond),
            tuple(params),
            order_by="bar_time ASC",
        )
