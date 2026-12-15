"""时钟点上的数据切片（推进时间之后、执行业务之前）。

消费者: scanner, enumerator

约定顺序:
  1. BE Timeline 推进 → on_tick(point)
  2. AsOfSlice 按 point 切 contracts（本服务）
  3. 业务消费 (point, sliced) — 不再自行 invent as_of 去 until

本文件:
- AsOfSlice: contract.until 聚合、当日 base bar、ready_date 门闩
  边界: 只负责「这一刻可见什么」；不负责日循环或 Investment
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Sequence

logger = logging.getLogger(__name__)


class AsOfSlice:
    """按时钟点 ``as_of`` 切出 per-entity 可见数据。

    边界:
    - 负责: until 聚合、base bar 校验、ready_date（until 前门闩）
    - 不负责: 推进日历、Investment、hooks
    - 调用方: scanner / entity / slice Enumerator 的 Executor（切数据阶段）
    """

    @staticmethod
    def ready_date_by_entity(
        base_contract: Any,
        entity_ids: Sequence[str],
        *,
        min_required: int,
        time_field: str = "",
    ) -> Dict[str, str]:
        """各 entity 最早可做事点 = 第 min_required 根 bar 的时间键；不足则空串。

        用于切片之前短路：as_of < ready 时不应为「做事」付 until。
        ``time_field`` 空则取 contract ``get_base_time_field()``，再退 ``bar_time``/``date``。
        """
        need = max(1, int(min_required or 1))
        out: Dict[str, str] = {}
        if base_contract is None:
            return {str(eid).strip(): "" for eid in entity_ids if str(eid).strip()}
        field = str(time_field or "").strip()
        if not field and hasattr(base_contract, "get_base_time_field"):
            try:
                field = str(base_contract.get_base_time_field() or "").strip()
            except Exception:
                field = ""
        for raw_id in entity_ids:
            entity_id = str(raw_id or "").strip()
            if not entity_id:
                continue
            rows = (
                base_contract.get_entity_data(entity_id)
                if hasattr(base_contract, "get_entity_data")
                else None
            )
            if not isinstance(rows, list) or len(rows) < need:
                out[entity_id] = ""
                continue
            row = rows[need - 1]
            if not isinstance(row, dict):
                out[entity_id] = ""
                continue
            if field and row.get(field) is not None:
                out[entity_id] = str(row.get(field) or "").strip()
            else:
                out[entity_id] = AsOfSlice.bar_time_key(row)
        return out

    @staticmethod
    def job_min_ready_date(ready_by_entity: Dict[str, str]) -> str:
        """job 内最早可做事日；全无 ready 则返回空串。"""
        dates = [
            str(d).strip() for d in (ready_by_entity or {}).values() if str(d).strip()
        ]
        return min(dates) if dates else ""

    @staticmethod
    def slice_contracts(
        entity_contracts: Dict[str, Any],
        as_of: str,
        *,
        perf: Optional[Any] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """按 ``as_of`` 切 contracts → ``{entity_id: {data_key: rows}}``。

        ``perf`` 可选，需实现 ``record_contract_until(data_key, seconds)``。
        """
        by_entity: Dict[str, Dict[str, Any]] = {}
        for data_key, contract in entity_contracts.items():
            try:
                until_t0 = time.perf_counter()
                sliced = contract.until(as_of=as_of)
                if perf is not None:
                    perf.record_contract_until(
                        str(data_key),
                        time.perf_counter() - until_t0,
                    )
            except Exception as exc:
                logger.error(
                    "Contract.until 失败：data_key=%s as_of=%s error=%s",
                    data_key,
                    as_of,
                    exc,
                    exc_info=True,
                )
                continue
            for entity_id, rows in sliced.items():
                by_entity.setdefault(entity_id, {})[data_key] = rows
        return by_entity

    @staticmethod
    def bar_time_key(bar: Any) -> str:
        """bar 时钟键：优先 ``bar_time``，否则 ``date``。"""
        if not isinstance(bar, dict):
            return ""
        return str(bar.get("bar_time") or bar.get("date") or "").strip()

    @staticmethod
    def base_bar(
        per_entity_slice: Dict[str, Any],
        *,
        base_data_key: str,
        as_of: str,
        min_required: int,
    ) -> Optional[Dict[str, Any]]:
        """当前 tick 的 base K 线；无 bar / 根数不足则 None。

        日线：``date == as_of``；亚日：``bar_time == as_of``。
        """
        base_rows = per_entity_slice.get(base_data_key)
        if not isinstance(base_rows, list) or not base_rows:
            return None
        last = base_rows[-1]
        key = AsOfSlice.bar_time_key(last)
        want = str(as_of or "").strip()
        if key != want:
            return None
        if len(base_rows) < min_required:
            return None
        for field in ("open", "high", "low", "close"):
            if field not in last:
                raise ValueError(f"K 线缺少字段 {field!r}: as_of={as_of}")
        return last

    @staticmethod
    def with_global(
        global_data: Optional[Dict[str, Any]],
        per_entity: Optional[Dict[str, Any]],
        as_of: str,
    ) -> Dict[str, Any]:
        """合并全局数据与本股切片。时间序列只保留当天及以前。"""
        from core.modules.strategy.core.services.entity_loader.global_pit import (
            GlobalPitCursor,
        )

        visible = GlobalPitCursor(global_data).visible(as_of)
        merged = dict(per_entity or {})
        if not visible:
            return merged
        return {**visible, **merged}


__all__ = ["AsOfSlice"]
