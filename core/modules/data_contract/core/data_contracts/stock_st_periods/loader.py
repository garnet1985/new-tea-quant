"""Stock ST periods Loader — ``sys_data_stock_st_periods``（直读表，不经 DM domain）。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames
from core.tables.stock.stock_st_periods.st_period_rules import (
    normalize_yyyymmdd,
    period_overlaps_window,
)


class StockStPeriodsLoader(BaseDataContractLoader):
    """按股加载 ST / *ST 警示时段（稀疏区间，非 K 线）。

    params 约定（与 ``BaseDataContractLoader`` 一致）：
    - ``load``：必须含 ``entity_id``；可选 ``start`` / ``end``
    - ``load_batch``：``entity_ids`` 与 params 分离；params 仅含 ``start`` / ``end`` 等
    """

    @staticmethod
    def _model() -> Any:
        return system_table(BaseTableNames.STOCK_ST_PERIODS.value)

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
            raise ValueError("加载 stock.st_periods 失败：缺少 entity_id")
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
        """保留与窗相交的时段；窗口前已生效的，把可见起点收到窗首日（起始值）。

        不把空 ``end_date`` 填成窗尾：仍有效的警示要一直标到摘帽。
        """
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


__all__ = ["StockStPeriodsLoader"]
