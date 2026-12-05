"""
开发样本股票宇宙：由 ``data.json`` 的 ``use_sample_stock_list`` 统一配置。

名单文件位于 ``core/modules/data_manager/core/dev/sample_stock_list/``（进 Git）。

全局约束（下游无感）：
- 抓取侧：entity / dependencies 经 ``slice_stock_list`` 截断；
- ``PersistenceService`` 写 per-stock 表前经 ``filter_records`` 过滤。
- ``ListService`` 读路径信任 DB，不感知样本宇宙。
"""
from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Set, Tuple

from core.infra.cmd_layout import i
from core.infra.project_context import ProjectContext
from core.modules.data_manager.base_tables import BaseTableNames

logger = logging.getLogger(__name__)

_STOCK_ID_FIELDS: Tuple[str, ...] = ("id", "stock_id")

# (table_name, id_column)
_PER_STOCK_PRUNE_TABLES: Tuple[Tuple[str, str], ...] = (
    (BaseTableNames.STOCK_KLINES.value, "id"),
    (BaseTableNames.STOCK_INDICATORS.value, "id"),
    (BaseTableNames.ADJ_FACTOR_EVENTS.value, "id"),
    (BaseTableNames.CORPORATE_FINANCE.value, "id"),
    (BaseTableNames.STOCK_ST_PERIODS.value, "stock_id"),
    (BaseTableNames.STOCK_HALT_PERIODS.value, "stock_id"),
    (BaseTableNames.MAP_STOCK_BOARD.value, "stock_id"),
    (BaseTableNames.MAP_STOCK_MARKET.value, "stock_id"),
    (BaseTableNames.MAP_SW_STOCK_INDUSTRY.value, "stock_id"),
    (BaseTableNames.MAP_STOCK_AREA.value, "stock_id"),
    (BaseTableNames.STOCK_LIST.value, "id"),
)


class SampleUniverse:
    """
    系统内开发样本股票宇宙（分层抽样 CSV + data.json 开关）。

    经 ``DataManager.sample_universe`` 访问，不从包根导出。
    """

    DEFAULT_COUNT = 500

    _DIR = Path(__file__).resolve().parents[1] / "dev" / "sample_stock_list"
    _ids_cache: ClassVar[Optional[List[str]]] = None
    _logged: ClassVar[bool] = False

    @classmethod
    def count(cls) -> Optional[int]:
        return ProjectContext.config.get_use_sample_stock_list()

    @classmethod
    def ids(cls) -> List[str]:
        """当前配置的样本宇宙股票 id 列表；未配置时为空。"""
        return list(cls._load_ids())

    @classmethod
    def is_active(cls) -> bool:
        n = cls.count()
        if not n:
            return False
        return cls.csv_path(n).is_file()

    @classmethod
    def directory(cls) -> Path:
        return cls._DIR

    @classmethod
    def csv_path(cls, count: int) -> Path:
        n = int(count)
        if n <= 0:
            raise ValueError(f"use_sample_stock_list 须为正整数: {count!r}")
        return cls.directory() / f"stratified_{n}.csv"

    @classmethod
    def invalidate_cache(cls) -> None:
        cls._ids_cache = None
        cls._logged = False

    @classmethod
    def _load_ids(cls) -> List[str]:
        if cls._ids_cache is not None:
            return cls._ids_cache

        n = cls.count()
        if not n:
            cls._ids_cache = []
            return cls._ids_cache

        p = cls.csv_path(n)
        if not p.is_file():
            logger.warning("use_sample_stock_list 文件不存在: %s", p)
            cls._ids_cache = []
            return cls._ids_cache

        ids: List[str] = []
        with p.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames or "id" not in reader.fieldnames:
                logger.warning("股票池 CSV 缺少 id 列: %s", p)
                cls._ids_cache = []
                return cls._ids_cache
            for row in reader:
                sid = str(row.get("id") or "").strip()
                if sid:
                    ids.append(sid)

        seen: Set[str] = set()
        ordered: List[str] = []
        for sid in ids:
            if sid in seen:
                continue
            seen.add(sid)
            ordered.append(sid)
        cls._ids_cache = ordered
        return cls._ids_cache

    @staticmethod
    def _stock_id_from_row(row: Any) -> str:
        if isinstance(row, dict):
            return str(row.get("id") or row.get("stock_id") or "").strip()
        return str(row).strip()

    @classmethod
    def _filter_rows_by_pool(cls, rows: Sequence[Any], pool_ids: Sequence[str]) -> List[Any]:
        if not pool_ids:
            return list(rows)

        by_id: Dict[str, Any] = {}
        for row in rows:
            sid = cls._stock_id_from_row(row)
            if sid and sid not in by_id:
                by_id[sid] = row

        out: List[Any] = []
        for sid in pool_ids:
            if sid in by_id:
                out.append(by_id[sid])
        return out

    @staticmethod
    def stock_id_field_for_schema(schema: Any) -> Optional[str]:
        """从表 schema 推断 per-stock 主键字段；非 per-stock 表返回 None。"""
        if not schema or not isinstance(schema, dict):
            return None
        pk = schema.get("primaryKey")
        if isinstance(pk, str):
            keys = [pk]
        elif isinstance(pk, list):
            keys = [str(k) for k in pk if k]
        else:
            return None
        for field in keys:
            if field in _STOCK_ID_FIELDS:
                return field
        return None

    @classmethod
    def filter_records(
        cls,
        records: List[Dict[str, Any]],
        schema: Any = None,
        *,
        id_field: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        将 per-stock 写入行限制在样本宇宙内；未配置或非 per-stock 表时原样返回。
        """
        if not records:
            return records

        pool_ids = cls._load_ids()
        if not pool_ids:
            return records

        col = id_field or cls.stock_id_field_for_schema(schema)
        if not col:
            return records

        allowed = set(pool_ids)
        out = [
            row
            for row in records
            if str(row.get(col) or "").strip() in allowed
        ]
        dropped = len(records) - len(out)
        if dropped:
            logger.info(
                i("attach") + " use_sample_stock_list=%s: 写入过滤 %s → %s 行（丢弃池外 %s 行，field=%s）",
                cls.count(),
                len(records),
                len(out),
                dropped,
                col,
            )
        return out

    @classmethod
    def slice_stock_list(cls, rows: List[Any]) -> List[Any]:
        """按 ``use_sample_stock_list`` 过滤 stock_list；未配置时原样返回。"""
        if not rows:
            return rows

        pool_ids = cls._load_ids()
        if not pool_ids:
            return rows

        sliced = cls._filter_rows_by_pool(rows, pool_ids)
        if not cls._logged:
            cls._logged = True
            logger.info(
                i("attach") + " use_sample_stock_list=%s: 全量 %s 只 → 池内 %s 只 (file=%s)",
                cls.count(),
                len(rows),
                len(sliced),
                cls.csv_path(cls.count() or 0),
            )
        return sliced

    @classmethod
    def slice_stock_list_in_dependencies(cls, deps: Dict[str, Any]) -> Dict[str, Any]:
        if "stock_list" not in deps:
            return deps
        raw = deps.get("stock_list")
        if not isinstance(raw, list):
            return deps
        sliced = cls.slice_stock_list(raw)
        if sliced is raw:
            return deps
        out = dict(deps)
        out["stock_list"] = sliced
        return out

    @classmethod
    def filter_paired(
        cls,
        main_records: List[Dict[str, Any]],
        raw_records: List[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """``stock_list`` handler：主表与 raw 维度行同步过滤。"""
        pool_ids = cls._load_ids()
        if not pool_ids:
            return main_records, raw_records

        allowed = set(pool_ids)
        main_out: List[Dict[str, Any]] = []
        raw_out: List[Dict[str, Any]] = []
        for idx, row in enumerate(main_records):
            sid = str(row.get("id") or "").strip()
            if sid not in allowed:
                continue
            main_out.append(row)
            raw_out.append(raw_records[idx] if idx < len(raw_records) else {})
        return main_out, raw_out

    @classmethod
    def prune(cls, data_manager: Any) -> int:
        """
        删除池外 per-stock 数据，使 DB 与 ``use_sample_stock_list`` 一致。

        Returns:
            删除行数合计（近似）。
        """
        pool_ids = cls._load_ids()
        if not pool_ids or not data_manager or not getattr(data_manager, "db", None):
            return 0

        db = data_manager.db
        placeholders = ",".join(["%s"] * len(pool_ids))
        params = tuple(pool_ids)
        deleted = 0

        eng = getattr(db, "engine", None)
        if eng is None or not hasattr(eng, "execute_write"):
            logger.warning("DB engine 不支持 execute_write，跳过 prune")
            return 0

        for table, col in _PER_STOCK_PRUNE_TABLES:
            try:
                sql = f"DELETE FROM {table} WHERE {col} NOT IN ({placeholders})"
                n = int(eng.execute_write(sql, params) or 0)
                if n:
                    deleted += n
                    logger.info("prune %s: 删除 %s 行（保留池内 %s 只）", table, n, len(pool_ids))
            except Exception:
                logger.exception("prune %s 失败", table)

        try:
            sql = f"DELETE FROM sys_data_tag_value WHERE entity_id NOT IN ({placeholders})"
            n = int(eng.execute_write(sql, params) or 0)
            if n:
                deleted += n
                logger.info("prune sys_data_tag_value: 删除 %s 行", n)
        except Exception:
            logger.exception("prune sys_data_tag_value 失败")

        return deleted
