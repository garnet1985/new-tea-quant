"""按本表 renew 算出的区间，从官网翻页写入这一张表。"""

from __future__ import annotations

import logging
import re
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from core.modules.data_manager import DataManager
from core.modules.data_source.core.catalog.display_names import DEFAULT_DISPLAY_NAMES
from core.modules.data_source.core.progress import tick_renew_leaf

logger = logging.getLogger(__name__)

_BATCH_IDS = 100
_BATCH_QUARTERS = 4
_QUARTER = re.compile(r"^(\d{4})Q([1-4])$")


def _keep_job(job: Any) -> bool:
    """两端都有时才比大小；空 start 表示开放请求，交给远端裁。"""
    start = str(getattr(job, "start_date", "") or "")
    end = str(getattr(job, "end_date", "") or "")
    return not start or not end or start <= end


def _source_date(handler: Any, value: Any) -> str:
    """官网按表自己的日期格式收区间。滚动窗口算出来的起点常常还是日历日。"""
    text = str(value or "").strip()
    if not text:
        return ""
    config = (getattr(handler, "context", None) or {}).get("config")
    getter = getattr(config, "get_date_format", None)
    date_format = str(getter() or "") if callable(getter) else ""
    if date_format not in ("quarterly", "quarter", "monthly", "month"):
        return text
    if date_format in ("quarterly", "quarter") and _QUARTER.match(text):
        return text
    if date_format in ("monthly", "month") and len(text) == 6 and text.isdigit():
        return text
    from core.modules.data_source.core.service.renew.renew_common_helper import (
        RenewCommonHelper,
    )

    converted = RenewCommonHelper.convert_date_to_format(text, date_format)
    return converted or text


def pull_table(handler: Any, jobs: List[Any]) -> int:
    """没有股票维度的表仍整表翻页。没有任务表示这次不用更新。"""
    if not jobs:
        print(f"[{handler.get_key()}] 已是最新，跳过", flush=True)
        return 0
    jobs = [job for job in jobs if _keep_job(job)]
    if not jobs:
        print(f"[{handler.get_key()}] 无需更新，跳过", flush=True)
        return 0
    bundle = jobs[0]
    config = handler.context.get("config")
    table = config.get_table_name()
    start = _source_date(handler, getattr(bundle, "start_date", None))
    end = _source_date(handler, getattr(bundle, "end_date", None))
    if not config.get_date_field():
        start = None
        end = None
    return _pull(handler, table, start, end)


def pull_entities(handler: Any, jobs: List[Any]) -> int:
    """先导入缓存文件，剩下的缺口按官网给出的单批只数和窗口入库。"""
    if not jobs:
        print(f"[{handler.get_key()}] 已是最新，跳过", flush=True)
        return 0
    for job in jobs:
        job.start_date = _source_date(handler, getattr(job, "start_date", None))
        job.end_date = _source_date(handler, getattr(job, "end_date", None))
    jobs = [job for job in jobs if _keep_job(job)]
    if not jobs:
        print(f"[{handler.get_key()}] 无需更新，跳过", flush=True)
        return 0
    provider = (handler.context.get("providers") or {}).get("ntq")
    if provider is None:
        raise ValueError("没有官网数据源 ntq")
    config = handler.context.get("config")
    table = config.get_table_name()
    jobs, saved, packs, limits = _apply_remote_plan(handler, provider, table, jobs)
    batches = _batches(jobs, limits)
    total = len(batches)
    source = str(handler.get_key() or "")
    if total == 0:
        if packs:
            tick_renew_leaf(packs, packs, source=source, detail=f"数据包 {packs}/{packs}")
        print(f"[{handler.get_key()}] 缓存已覆盖，无需按批拉取", flush=True)
        return saved
    # 数据包和批次算进同一条进度。数据包导完时如果还要按批拉，不能先到 100%。
    span = packs + total
    if packs:
        tick_renew_leaf(packs, span, source=source, detail=f"数据包 {packs}/{packs}")
    for index, (ids, start, end) in enumerate(batches, start=1):
        wrote, page = _pull_batch(handler, provider, table, ids, start, end)
        saved += wrote
        if page is not None and not page.get("next_start"):
            for entity_id in ids:
                _note_settled(handler, entity_id, page)
        line = f"抓取 {index}/{total}，已写入 {saved} 行"
        print(f"[{handler.get_key()}] {line}", flush=True)
        tick_renew_leaf(packs + index, span, source=source, detail=line)
    print(f"[{handler.get_key()}] 抓取结束 {total}/{total}，已写入 {saved} 行", flush=True)
    return saved


def _pull_batch(
    handler: Any,
    provider: Any,
    table: str,
    ids: List[str],
    start: str,
    end: str,
) -> Tuple[int, Optional[Dict[str, Any]]]:
    """拉一批。官网用空的 500 打断时，把这一批拆开再拉。"""
    try:
        page = provider.sync_batch(table, ids, start=start, end=end)
    except Exception as exc:
        if not _empty_http_500(exc):
            raise
        parts = _split_failed_batch(ids, start, end)
        if not parts:
            raise
        print(f"[{handler.get_key()}] 这一批官网没有返回，拆开再拉", flush=True)
        saved = 0
        settled: Optional[Dict[str, Any]] = None
        for part_ids, part_start, part_end in parts:
            wrote, page = _pull_batch(handler, provider, table, part_ids, part_start, part_end)
            saved += wrote
            if page is not None and not page.get("next_start"):
                settled = page
        return saved, settled
    rows = page.get("rows") or []
    if not rows or handler.context.get("is_dry_run"):
        return 0, page
    _upsert(handler, table, rows)
    return len(rows), page


def _empty_http_500(exc: BaseException) -> bool:
    """官网这一批在写出响应前就断了，正文是空的，客户端只看到 HTTP 500。"""
    current: Optional[BaseException] = exc
    for _ in range(4):
        if current is None:
            return False
        if str(current) == "HTTP 500":
            return True
        nxt = current.__cause__
        if nxt is None:
            nxt = getattr(current, "original_error", None)
        current = nxt if isinstance(nxt, BaseException) else None
    return False


def _split_failed_batch(ids: List[str], start: str, end: str) -> List[Tuple[List[str], str, str]]:
    """先按股票对半拆。只剩一只时，再把日期拆成两段。"""
    if len(ids) > 1:
        mid = len(ids) // 2
        return [(ids[:mid], start, end), (ids[mid:], start, end)]
    if _QUARTER.match(start) and _QUARTER.match(end):
        left = _quarter_index(start)
        right = _quarter_index(end)
        if left is None or right is None or left >= right:
            return []
        mid = (left + right) // 2
        return [
            (ids, start, _quarter_label(mid)),
            (ids, _quarter_label(mid + 1), end),
        ]
    first = _parse_ymd(start)
    last = _parse_ymd(end)
    if first is None or last is None or first >= last:
        return []
    mid = first + (last - first) // 2
    nxt = mid + timedelta(days=1)
    return [
        (ids, start, mid.strftime("%Y%m%d")),
        (ids, nxt.strftime("%Y%m%d"), end),
    ]


def _pull(handler: Any, table: str, start: Optional[str], end: Optional[str]) -> int:
    provider = (handler.context.get("providers") or {}).get("ntq")
    if provider is None:
        raise ValueError("没有官网数据源 ntq")
    if start and end and str(start) > str(end):
        print(f"[{handler.get_key()}] 无需更新，跳过", flush=True)
        return 0
    label = DEFAULT_DISPLAY_NAMES.get(handler.get_key(), table)
    progress = handler.progress
    pages = 0
    saved = 0
    total: Optional[int] = None
    begun = time.perf_counter()
    cursor = start
    while True:
        pages += 1
        progress.page(table, label, pages, saved, total)
        page = provider.sync(table, start=cursor, end=end)
        if total is None and isinstance(page.get("total"), int):
            total = page["total"]
        rows = page.get("rows") or []
        if rows and not handler.context.get("is_dry_run"):
            _upsert(handler, table, rows)
            saved += len(rows)
        nxt = page.get("next_start")
        if not nxt:
            _note_settled(handler, None, page)
            break
        cursor = str(nxt)
    progress.table_done(table, label, saved, time.perf_counter() - begun)
    logger.info("官网同步 %s 写入 %s 行", table, saved)
    return saved


def _apply_remote_plan(handler: Any, provider: Any, table: str, jobs: List[Any]) -> tuple:
    """一次把缺口交给远端。先导入它指定的文件，再只留下它点名的单股区间。"""
    if not hasattr(provider, "plan_entities"):
        return jobs, 0, 0, _batch_limits(None)
    ranges = []
    for job in jobs:
        entity_id = _entity_id(job)
        start = str(getattr(job, "start_date", "") or "")
        end = str(getattr(job, "end_date", "") or "")
        if entity_id and start and end:
            ranges.append({"id": entity_id, "start": start, "end": end})
    if not ranges:
        return jobs, 0, 0, _batch_limits(None)
    try:
        plan = provider.plan_entities(table, ranges, "all")
    except Exception:
        print(f"[{handler.get_key()}] 远端没有返回更新计划，改为按批拉取", flush=True)
        logger.warning("官网没有返回更新计划，改为按股票拉取", exc_info=True)
        return jobs, 0, 0, _batch_limits(None)
    limits = _batch_limits(plan)
    files = [item for item in (plan.get("files") or []) if isinstance(item, dict) and item.get("path")]
    left = []
    for item in plan.get("stocks") or []:
        if not isinstance(item, dict):
            continue
        entity_id = str(item.get("id") or "")
        start = _source_date(handler, item.get("start"))
        end = _source_date(handler, item.get("end"))
        if entity_id and start and end:
            left.append(_planned_job(entity_id, start, end))
    if not files:
        print(f"[{handler.get_key()}] 远端计划：没有缓存文件，按批补 {len(left)} 只", flush=True)
    else:
        spans = []
        for item in files:
            label = f"{item.get('from') or '?'}–{item.get('through') or '?'}"
            if label not in spans:
                spans.append(label)
        spans = "，".join(spans)
        print(
            f"[{handler.get_key()}] 远端计划：{len(files)} 个数据包（{spans}），导入后再按批补 {len(left)} 只",
            flush=True,
        )
    saved = 0
    total_files = len(files)
    # 远端计划已经给出剩下要按批拉的股票，数据包阶段就按「包 + 批次」计进度。
    ahead = len(_batches(left, limits))
    span = total_files + ahead if ahead else total_files
    for index, item in enumerate(files, start=1):
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "")
        through = str(item.get("through") or "")
        try:
            imported = _import_snapshot(handler, provider, table, path)
        except Exception:
            print(f"[{handler.get_key()}] 数据包导入失败，改为按股票拉取", flush=True)
            logger.warning("数据包导入失败", exc_info=True)
            return jobs, saved, index - 1, limits
        saved += imported
        tick_renew_leaf(
            index,
            span,
            source=str(handler.get_key() or ""),
            detail=f"数据包 {index}/{total_files}",
        )
        print(
            f"[{handler.get_key()}] 数据包 {index}/{total_files} 已导入 {imported} 行，截止 {through}",
            flush=True,
        )
    return left, saved, total_files, limits


def _batch_limits(plan: Optional[Dict[str, Any]]) -> Dict[str, Optional[int]]:
    """官网没说上限时，仍按现在线上的 100 只、一年。"""
    ids = _BATCH_IDS
    days: Optional[int] = None
    quarters = _BATCH_QUARTERS
    if isinstance(plan, dict):
        raw_ids = plan.get("batch_ids")
        if isinstance(raw_ids, int) and raw_ids > 0:
            ids = raw_ids
        raw_days = plan.get("batch_days")
        if isinstance(raw_days, int) and raw_days > 0:
            days = raw_days
        raw_quarters = plan.get("batch_quarters")
        if isinstance(raw_quarters, int) and raw_quarters > 0:
            quarters = raw_quarters
    return {"ids": ids, "days": days, "quarters": quarters}


def _batches(jobs: List[Any], limits: Optional[Dict[str, Optional[int]]] = None) -> List[Tuple[List[str], str, str]]:
    """窗口重叠的股票并进同一段，再按官网给的只数切开。"""
    limits = limits or _batch_limits(None)
    batch_ids = int(limits.get("ids") or _BATCH_IDS)
    parsed: List[Tuple[str, str, str]] = []
    for job in jobs:
        entity_id = _entity_id(job)
        start = str(getattr(job, "start_date", "") or "")
        end = str(getattr(job, "end_date", "") or "")
        if not entity_id or not start or not end or start > end:
            continue
        parsed.append((entity_id, start, end))
    if not parsed:
        return []
    span_start = min(item[1] for item in parsed)
    span_end = max(item[2] for item in parsed)
    batches: List[Tuple[List[str], str, str]] = []
    for chunk_start, chunk_end in _closed_chunks(span_start, span_end, limits):
        ids: List[str] = []
        starts: List[str] = []
        ends: List[str] = []
        for entity_id, start, end in parsed:
            if start > chunk_end or end < chunk_start:
                continue
            if entity_id not in ids:
                ids.append(entity_id)
            starts.append(max(start, chunk_start))
            ends.append(min(end, chunk_end))
        if not ids:
            continue
        req_start = min(starts)
        req_end = max(ends)
        for offset in range(0, len(ids), batch_ids):
            batches.append((ids[offset:offset + batch_ids], req_start, req_end))
    return batches


def _closed_chunks(start: str, end: str, limits: Optional[Dict[str, Optional[int]]] = None) -> List[Tuple[str, str]]:
    """闭区间切块。下一块从上一段结束日的次日（或下一季度）开始。"""
    limits = limits or _batch_limits(None)
    if "Q" in start or "Q" in end:
        return _quarter_chunks(start, end, int(limits.get("quarters") or _BATCH_QUARTERS))
    days = limits.get("days")
    return _day_chunks(start, end, days if isinstance(days, int) else None)


def _day_chunks(start: str, end: str, span_days: Optional[int] = None) -> List[Tuple[str, str]]:
    cursor = _parse_ymd(start)
    last = _parse_ymd(end)
    if cursor is None or last is None:
        return [(start, end)] if start <= end else []
    chunks: List[Tuple[str, str]] = []
    while cursor <= last:
        if span_days is None:
            chunk_end = min(last, _batch_day_limit(cursor))
        else:
            chunk_end = min(last, cursor + timedelta(days=max(1, span_days) - 1))
        chunks.append((cursor.strftime("%Y%m%d"), chunk_end.strftime("%Y%m%d")))
        cursor = chunk_end + timedelta(days=1)
    return chunks


def _batch_day_limit(start: date) -> date:
    """这一年开始后、同一日历日的前一天。2 月 29 日的周年日按 2 月 28 日。"""
    year = start.year + 1
    if start.month == 2 and start.day == 29:
        anniversary = date(year, 2, 28)
    else:
        anniversary = date(year, start.month, start.day)
    return anniversary - timedelta(days=1)


def _parse_ymd(value: str) -> Optional[date]:
    text = value.strip()
    if len(text) != 8 or not text.isdigit():
        return None
    try:
        parsed = date(int(text[0:4]), int(text[4:6]), int(text[6:8]))
    except ValueError:
        return None
    if parsed.strftime("%Y%m%d") != text:
        return None
    return parsed


def _quarter_chunks(start: str, end: str, span_quarters: int = _BATCH_QUARTERS) -> List[Tuple[str, str]]:
    left = _quarter_index(start)
    right = _quarter_index(end)
    if left is None or right is None:
        return [(start, end)] if start <= end else []
    width = max(1, span_quarters)
    chunks: List[Tuple[str, str]] = []
    cursor = left
    while cursor <= right:
        chunk_end = min(right, cursor + width - 1)
        chunks.append((_quarter_label(cursor), _quarter_label(chunk_end)))
        cursor = chunk_end + 1
    return chunks


def _quarter_index(value: str) -> Optional[int]:
    match = _QUARTER.match(value.strip())
    if match is None:
        return None
    return int(match.group(1)) * 4 + int(match.group(2)) - 1


def _quarter_label(index: int) -> str:
    year, quarter = divmod(index, 4)
    return f"{year}Q{quarter + 1}"


def _planned_job(entity_id: str, start: str, end: str) -> Any:
    job = type("Planned", (), {})()
    job.start_date = start
    job.end_date = end
    job.apis = [type("Api", (), {"params": {"id": entity_id}})()]
    return job


def _import_snapshot(handler: Any, provider: Any, table: str, path: str) -> int:
    if handler.context.get("is_dry_run"):
        return 0
    if not path:
        raise ValueError("数据包没有地址")
    payload = provider.download(path)
    import csv
    import gzip
    import io

    if payload.startswith(b"\x1f\x8b"):
        payload = gzip.decompress(payload)
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    saved = 0
    chunk: List[Dict[str, Any]] = []
    for row in reader:
        chunk.append(dict(row))
        if len(chunk) >= 1000:
            _upsert(handler, table, chunk)
            saved += len(chunk)
            chunk = []
    if chunk:
        _upsert(handler, table, chunk)
        saved += len(chunk)
    return saved


def _entity_id(bundle: Any) -> str:
    for api in getattr(bundle, "apis", None) or []:
        params = getattr(api, "params", None) or {}
        entity_id = params.get("id")
        if entity_id:
            return str(entity_id)
    return ""


def list_rows(handler: Any) -> List[Dict[str, Any]]:
    """股票列表和行业分类要交给下游当实体名单，不能只交空列表。"""
    if handler.get_key() not in ("stock_list", "sw_industry"):
        return []
    manager = handler.context.get("data_manager")
    if manager is None:
        manager = DataManager.get_instance()
    config = handler.context.get("config")
    if manager is None or config is None:
        return []
    model = manager.get_table(config.get_table_name())
    if model is None or not hasattr(model, "load"):
        return []
    try:
        rows = model.load() or []
    except Exception:
        logger.warning("读取 %s 作为下游名单失败", handler.get_key(), exc_info=True)
        return []
    return list(rows)


_BLANK_AS_NULL = {"float", "double", "decimal", "int", "integer", "bigint", "smallint", "tinyint", "date", "datetime"}


def _blank_as_null(schema: Dict[str, Any], rows: List[Dict[str, Any]]) -> None:
    """CSV 里的空单元格是空字符串。数字和日期列要写成 NULL。"""
    names = set()
    for field in schema.get("fields") or []:
        if not isinstance(field, dict):
            continue
        if str(field.get("type") or "").lower() in _BLANK_AS_NULL and field.get("name"):
            names.add(field["name"])
    if not names:
        return
    for row in rows:
        for name in names:
            value = row.get(name)
            if isinstance(value, str) and value.strip() == "":
                row[name] = None


def _upsert(handler: Any, table: str, rows: List[Dict[str, Any]]) -> None:
    manager = handler.context.get("data_manager")
    if manager is None:
        manager = DataManager.get_instance() or DataManager()
    model = manager.get_table(table)
    if model is None or not hasattr(model, "upsert_many"):
        raise ValueError(f"本地表不能写入: {table}")
    schema = model.load_schema() or {}
    primary_key = schema.get("primaryKey")
    if isinstance(primary_key, str):
        unique_keys = [primary_key]
    elif isinstance(primary_key, list) and primary_key:
        unique_keys = list(primary_key)
    else:
        raise ValueError(f"{table} 没有主键，无法同步")
    _blank_as_null(schema, rows)
    model.upsert_many(rows, unique_keys)
    _note_rows(handler, rows)


def _note_rows(handler: Any, rows: List[Dict[str, Any]]) -> None:
    try:
        from core.modules.data_source.core.service.renew_progress import remember_written_rows

        remember_written_rows(handler, rows)
    except Exception:
        logger.warning("写入后没能记下已经更新到的数据日期", exc_info=True)


def _note_settled(handler: Any, entity_id: Optional[str], page: Dict[str, Any]) -> None:
    settled = page.get("settled_through") if isinstance(page, dict) else None
    if not isinstance(settled, str) or not settled.strip():
        return
    rows = page.get("rows") if isinstance(page, dict) else None
    # 区间被判成空的（一页都没有，total 也是 0）不能当成已经读完。
    if not rows and page.get("total") == 0:
        return
    try:
        from core.modules.data_source.core.service.renew_progress import remember_settled

        remember_settled(handler, entity_id, settled)
    except Exception:
        logger.warning("没能记下官网已经读完的数据日期", exc_info=True)
