"""全局时序的可见窗口。

时间序列按日期截断后再交给钩子。静态表原样保留。
共享内存里用 ``PIT_KEY`` 记下哪些键要截、时间字段叫什么。
"""
from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

PIT_KEY = "__ntq_global_time_fields__"
SHM_SCHEMA = "global_shm_v1"


def _stamp(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    from core.infra.utils import Utils

    return Utils.date.normalize_str(text) or text


def _sorted_rows(rows: list, field: str) -> list:
    """游标遇到第一条晚于当天的记录就停，所以先按时间升序。"""

    def key(row: Any) -> str:
        if not isinstance(row, dict):
            return ""
        return _stamp(row.get(field))

    return sorted(rows, key=key)


def filter_rows(
    rows: Any,
    *,
    time_field: str,
    start: str = "",
    end: str = "",
    as_of: str = "",
) -> Any:
    """留下时间落在窗口内的行。``as_of`` 含当天。不是 list 则原样返回。"""
    if not isinstance(rows, list):
        return rows
    field = str(time_field or "").strip() or "date"
    start_s = _stamp(start)
    end_s = _stamp(end)
    as_of_s = _stamp(as_of)
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        stamp = _stamp(row.get(field))
        if not stamp:
            continue
        if start_s and stamp < start_s:
            continue
        if end_s and stamp > end_s:
            continue
        if as_of_s and stamp > as_of_s:
            continue
        out.append(row)
    return out


def pack_shm(data: Mapping[str, Any], time_fields: Mapping[str, str]) -> Any:
    """无时间字段时保持旧的纯 dict，已有测试和旧读取不受影响。"""
    fields = {
        str(key): str(field)
        for key, field in (time_fields or {}).items()
        if str(key).strip() and str(field).strip()
    }
    if not fields:
        return dict(data)
    return {
        "schema": SHM_SCHEMA,
        "data": dict(data),
        "time_fields": fields,
    }


def unpack_shm(loaded: Any) -> Dict[str, Any]:
    """读出数据，并把时间字段表挂在 ``PIT_KEY`` 上，合并前再剥掉。"""
    if (
        isinstance(loaded, dict)
        and loaded.get("schema") == SHM_SCHEMA
        and isinstance(loaded.get("data"), dict)
    ):
        data = dict(loaded["data"])
        fields = loaded.get("time_fields") or {}
        if isinstance(fields, dict) and fields:
            data[PIT_KEY] = dict(fields)
        return data
    if isinstance(loaded, dict):
        return dict(loaded)
    return {}


def visible_global(global_data: Optional[Mapping[str, Any]], as_of: str) -> Dict[str, Any]:
    """当前时点可见的全局数据。时间序列不含 ``as_of`` 之后的行。"""
    return GlobalPitCursor(global_data).visible(as_of)


class GlobalPitCursor:
    """一个 worker 里的全局时序游标。

    契约上的 ``_global`` cursor 带不进共享内存。这里在已经装好的列表上做同样的事：
    时间只往前走，每一行只看一次；同一个 ``as_of`` 所有股票共用一份列表。
    """

    def __init__(self, global_data: Optional[Mapping[str, Any]] = None) -> None:
        raw = dict(global_data or {})
        fields = raw.pop(PIT_KEY, None)
        if not isinstance(fields, dict):
            fields = {}
        self._static: Dict[str, Any] = {}
        self._series: Dict[str, Dict[str, Any]] = {}
        for key, value in raw.items():
            field = str(fields.get(key) or "").strip()
            if field and isinstance(value, list):
                self._series[key] = {
                    "rows": _sorted_rows(value, field),
                    "field": field,
                    "next": 0,
                    "acc": [],
                }
            else:
                self._static[key] = value
        self._as_of = ""
        self._view: Optional[Dict[str, Any]] = None

    def visible(self, as_of: str) -> Dict[str, Any]:
        day = str(as_of or "").strip()
        if self._view is not None and day == self._as_of:
            return self._view
        if self._as_of and _stamp(day) < _stamp(self._as_of):
            self._rewind()
        limit = _stamp(day)
        for state in self._series.values():
            rows = state["rows"]
            field = state["field"]
            index = state["next"]
            acc = state["acc"]
            count = len(rows)
            while index < count:
                row = rows[index]
                if not isinstance(row, dict):
                    index += 1
                    continue
                stamp = _stamp(row.get(field))
                if not stamp:
                    index += 1
                    continue
                if limit and stamp > limit:
                    break
                acc.append(row)
                index += 1
            state["next"] = index
        view = dict(self._static)
        for key, state in self._series.items():
            view[key] = list(state["acc"])
        self._as_of = day
        self._view = view
        return view

    def merge(self, per_entity: Optional[Mapping[str, Any]], as_of: str) -> Dict[str, Any]:
        visible = self.visible(as_of)
        merged = dict(per_entity or {})
        if not visible:
            return merged
        return {**visible, **merged}

    def _rewind(self) -> None:
        for state in self._series.values():
            state["next"] = 0
            state["acc"] = []
        self._as_of = ""
        self._view = None
