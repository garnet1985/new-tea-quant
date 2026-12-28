"""股票 K 线。从官网续传，更新方式在 settings.py。"""

from typing import Any, Dict, List, Optional, Tuple

from core.modules.data_source.contracts import DataSourceConfig, DataSourceHooks


def union_term_windows(
    entity_date_ranges: Dict[str, Tuple[str, str]],
) -> Dict[str, Tuple[str, str]]:
    """把 ``股票::周期`` 的缺口收成每只股票一段窗口。起点晚于终点的周期丢掉。"""
    grouped: Dict[str, List[Tuple[str, str]]] = {}
    for key, date_range in (entity_date_ranges or {}).items():
        if "::" not in str(key):
            continue
        stock_id, _term = str(key).split("::", 1)
        stock_id = stock_id.strip()
        if not stock_id or not date_range or len(date_range) != 2:
            continue
        start = str(date_range[0] or "").strip()
        end = str(date_range[1] or "").strip()
        if not start or not end or start > end:
            continue
        grouped.setdefault(stock_id, []).append((start, end))
    windows: Dict[str, Tuple[str, str]] = {}
    for stock_id, ranges in grouped.items():
        windows[stock_id] = (
            min(start for start, _end in ranges),
            max(end for _start, end in ranges),
        )
    return windows


class StockKlinesHooks(DataSourceHooks):
    """绑定表 sys_data_stock_klines。"""

    def on_after_build_jobs(
        self,
        context: Dict[str, Any],
        jobs: List[Any],
        entity_date_ranges: Dict[str, Tuple[str, str]],
    ) -> List[Any]:
        """框架按周期算出缺口后，同一只股票收成一次官网请求。"""
        windows = union_term_windows(entity_date_ranges)
        if not windows:
            return []
        config = context.get("config")
        if not isinstance(config, DataSourceConfig):
            return jobs or []
        apis_conf = config.get_apis()
        rebuilt: List[Any] = []
        seen = set()
        for entity_info in self._stock_rows(context):
            stock_id = self._stock_id(entity_info)
            if not stock_id or stock_id in seen:
                continue
            seen.add(stock_id)
            window = windows.get(stock_id)
            if window is None:
                continue
            job = self.ds._build_job({"id": stock_id}, apis_conf, window)
            if job is not None:
                rebuilt.append(job)
        return rebuilt

    def _stock_rows(self, context: Dict[str, Any]) -> List[Any]:
        if self.ds is not None and hasattr(self.ds, "_get_entity_list"):
            rows = self.ds._get_entity_list()
            if rows:
                return list(rows)
        if "stock_list" in context:
            return list(context.get("stock_list") or [])
        deps = context.get("dependencies") or {}
        return list(deps.get("stock_list") or [])

    def _stock_id(self, entity_info: Any) -> Optional[str]:
        if isinstance(entity_info, dict):
            value = entity_info.get("id")
        else:
            value = entity_info
        text = str(value or "").strip()
        return text or None
