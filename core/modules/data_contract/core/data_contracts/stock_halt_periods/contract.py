"""Stock halt periods Contract — ``sys_data_stock_halt_periods``（直读表）。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_key_contract import BaseContract
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames
from core.tables.stock.stock_halt_periods.halt_period_rules import (
    normalize_yyyymmdd,
    period_overlaps_window,
)


class StockHaltPeriodsContract(BaseContract):
    """按股加载停牌时段（稀疏区间）。

    params：``load`` 须含 ``entity_id``；可选 ``start`` / ``end``。
    """

    @staticmethod
    def _model() -> Any:
        return system_table(BaseTableNames.STOCK_HALT_PERIODS.value)

    @classmethod
    def _load_by_stock(cls, stock_id: str) -> List[Dict[str, Any]]:
        return list(cls._model().load_by_stock(str(stock_id).strip()) or [])

    @classmethod
    def _load_overlapping_grouped(
        cls,
        stock_ids: Sequence[str],
        *,
        period_start: str,
        period_end: str,
    ) -> Dict[str, List[Dict[str, Any]]]:
        rows = cls._model().load_overlapping_window(
            stock_ids,
            normalize_yyyymmdd(period_start),
            normalize_yyyymmdd(period_end),
        )
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows or []:
            sid = str(row.get("stock_id") or "").strip()
            if not sid:
                continue
            grouped.setdefault(sid, []).append(row)
        return grouped

    def load(self, params: Mapping[str, Any]) -> List[Dict[str, Any]]:
        entity_id = params.get("entity_id")
        if entity_id is None or not str(entity_id).strip():
            raise ValueError("加载 stock.halt_periods 失败：缺少 entity_id")
        entity_id = str(entity_id).strip()
        rows = self._load_by_stock(entity_id)
        return self._clip_to_window(rows, params)

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, List[Dict[str, Any]]]:
        ids = [str(x).strip() for x in entity_ids if str(x).strip()]
        if not ids:
            return {}

        start = normalize_yyyymmdd(params.get("start") or "")
        end = normalize_yyyymmdd(params.get("end") or "")

        if start and end:
            grouped = self._load_overlapping_grouped(
                ids, period_start=start, period_end=end
            )
        else:
            grouped = {sid: self._load_by_stock(sid) for sid in ids}

        out: Dict[str, List[Dict[str, Any]]] = {}
        for sid in ids:
            out[sid] = self._clip_to_window(list(grouped.get(sid) or []), params)
        return out

    @staticmethod
    def _clip_to_window(
        rows: List[Dict[str, Any]],
        params: Mapping[str, Any],
    ) -> List[Dict[str, Any]]:
        start = normalize_yyyymmdd(params.get("start") or "")
        end = normalize_yyyymmdd(params.get("end") or "")
        if not start and not end:
            return list(rows)
        win_start = start or "00010101"
        win_end = end or "99991231"
        clipped: List[Dict[str, Any]] = []
        for row in rows:
            if not period_overlaps_window(row, win_start, win_end):
                continue
            item = dict(row)
            row_start = normalize_yyyymmdd(item.get("start_date"))
            row_end = normalize_yyyymmdd(item.get("end_date"))
            if start and row_start and row_start < start:
                item["start_date"] = start
            if end and row_end and row_end > end:
                item["end_date"] = end
            clipped.append(item)
        return clipped


__all__ = ["StockHaltPeriodsContract"]
