"""按 id + 日期窗读表的共用基类（indicators / moneyflow 等）。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ... import BaseDataService
from core.infra.utils import Utils


class DateRangedTableService(BaseDataService):
    """``sys_*`` 日频表：``load_range`` / ``load_batch``。"""

    table_name: str = ""

    def __init__(self, data_manager: Any) -> None:
        super().__init__(data_manager)
        self._model = None

    def _get_model(self):
        if self._model is None:
            self._model = self.data_manager.get_table(self.table_name)
        return self._model

    def load_range(
        self,
        stock_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        model = self._get_model()
        conditions = ["id = %s"]
        params: list[Any] = [stock_id]

        start = (
            Utils.date.normalize(start_date, fmt=Utils.date.FMT_YYYYMMDD)
            if start_date
            else None
        )
        end = (
            Utils.date.normalize(end_date, fmt=Utils.date.FMT_YYYYMMDD)
            if end_date
            else None
        )
        if start:
            conditions.append("date >= %s")
            params.append(start)
        if end:
            conditions.append("date <= %s")
            params.append(end)

        where_clause = " AND ".join(conditions)
        return model.load(where_clause, tuple(params), order_by="date ASC")

    def load_batch(
        self,
        stock_ids: List[str],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        if not stock_ids:
            return {}

        model = self._get_model()
        start = (
            Utils.date.normalize(start_date, fmt=Utils.date.FMT_YYYYMMDD)
            if start_date
            else None
        )
        end = (
            Utils.date.normalize(end_date, fmt=Utils.date.FMT_YYYYMMDD)
            if end_date
            else None
        )

        placeholders = ",".join(["%s"] * len(stock_ids))
        conditions = [f"id IN ({placeholders})"]
        params: list[Any] = list(stock_ids)

        if start:
            conditions.append("date >= %s")
            params.append(start)
        if end:
            conditions.append("date <= %s")
            params.append(end)

        where_clause = " AND ".join(conditions)
        all_rows = model.load(where_clause, tuple(params), order_by="id ASC, date ASC")

        result: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in stock_ids}
        for row in all_rows:
            sid = row.get("id", "")
            if sid in result:
                result[sid].append(row)
        return result
