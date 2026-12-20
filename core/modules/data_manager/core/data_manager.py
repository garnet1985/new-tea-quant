#!/usr/bin/env python3
"""
数据管理服务 - 统一的数据访问层（driver）

职责：
- 管理 DatabaseManager（唯一持有者）
- 初始化数据库和表结构
- 提供统一的数据访问 API（get_table 等）
- 协调各个 DataService

表名定义：
-   表名由 DataManager 配合 PathManager 发现（core/tables、userspace/extensions/tables），
  core 表须 sys_ 前缀，userspace 表无前缀限制；get_table(table_name) 使用实际表名字符串。

架构：
- DataManager: 数据访问层入口，管理 DB 和 DataServices
- DataServices: stock / sw / macro / calendar / index / db_cache / backup_restore
"""
from core.infra.cmd_layout import i
from typing import Any, Dict, List, Optional, Type
import logging
import sys
import threading
import types
import importlib
import importlib.util
import inspect
from pathlib import Path

from core.infra.db.contracts import DatabaseManager
from core.infra.discovery import Discovery
from core.infra.project_context import ProjectContext
from core.modules.data_manager.core.sample_universe.sample_universe import SampleUniverse

logger = logging.getLogger(__name__)


class DataManager:
    """
    数据管理服务（数据访问总入口，driver）

    职责：
    - 唯一持有和管理 DatabaseManager
    - 初始化数据库、连接池、表结构（Base Tables + 策略表）
    - 提供统一的数据访问 API（get_table 等；表名即发现并注册后的实际表名）
    - 协调各 DataService（stock / sw / macro / calendar / index / db_cache / backup_restore）

    单例模式：
    - 单进程环境下：使用同一个实例（线程安全）
    - 多进程环境下：每个进程有独立的实例（进程间内存不共享）
    - 支持通过 force_new=True 强制创建新实例

    使用方式：
        from core.modules.data_manager import DataManager

        # 自动使用单例（推荐）
        data_mgr = DataManager(is_verbose=True)
        data_mgr.initialize()
        klines = data_mgr.stock.kline.load('000001.SZ', term='daily')

        # 强制创建新实例（不推荐，除非有特殊需求）
        data_mgr = DataManager(is_verbose=True, force_new=True)
    """
    
    sample_universe = SampleUniverse

    # 单例实例（每个进程独立）
    _instance: Optional['DataManager'] = None
    _lock = threading.Lock()  # 单例 __new__ 锁
    _initialize_lock = threading.Lock()  # 首次 initialize 锁（BFF 并发 API 防双开 DuckDB）
    
    @classmethod
    def reset_instance(cls):
        """
        重置单例实例（主要用于测试或特殊场景）
        
        注意：此方法会清除当前的单例实例，下次创建时会重新初始化
        """
        with cls._lock:
            cls._instance = None
    
    @classmethod
    def get_instance(cls) -> Optional['DataManager']:
        """
        获取当前的单例实例（如果存在）
        
        Returns:
            DataManager 实例，如果不存在则返回 None
        """
        return cls._instance
    
    def __new__(cls, db: Optional[DatabaseManager] = None, is_verbose: bool = False, force_new: bool = False):
        """
        单例模式实现
        
        Args:
            db: 可选的 DatabaseManager 实例
            is_verbose: 是否输出详细日志
            force_new: 是否强制创建新实例（默认 False，使用单例）
        
        Returns:
            DataManager 实例
        """
        # 如果强制创建新实例，直接创建
        if force_new:
            instance = super().__new__(cls)
            return instance
        
        # 单例模式：如果实例不存在，创建新实例
        if cls._instance is None:
            with cls._lock:
                # 双重检查，避免多线程竞争
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, db: Optional[DatabaseManager] = None, is_verbose: bool = False, force_new: bool = False):
        """
        初始化数据管理器

        Args:
            db: 可选的 DatabaseManager 实例，如果提供则使用该实例，否则创建新实例
            is_verbose: 是否输出详细日志
            force_new: 是否强制创建新实例（单例模式下忽略）
        
        注意：
            - 初始化会自动调用 initialize()，无需手动调用
            - initialize() 是幂等的，多次调用只会执行一次
            - 单例模式下，如果实例已初始化，会复用现有实例的配置
        """
        # 单例模式：连接仍可用时复用；DuckDB 让锁后 db 已关，必须重新 initialize
        if hasattr(self, '_initialized') and self._initialized and self._main_db_ready():
            # 如果提供了新的参数，更新配置（但保持已初始化的状态）
            if is_verbose and not self.is_verbose:
                self.is_verbose = is_verbose
            return
        if hasattr(self, '_initialized') and self._initialized:
            self._initialized = False
        
        self.is_verbose = is_verbose
        self.db = db
        self._initialized = False

        # DataService 主类（跨service协调器）
        self._data_service = None

        # Table 缓存（table_name -> Model 类）
        # Base Tables 自动发现，用户自定义 Tables 通过 register_table 注册
        self._table_cache: Dict[str, Type[Any]] = {}
        
        # 自动初始化（幂等，多次调用只执行一次）
        self.initialize()
        DataManager.ensure_duckdb_pool_holder_resolver()
    
    def initialize(self):
        """
        初始化数据管理器
        
        步骤：
        1. 创建并初始化 DatabaseManager（连接池）
        2. 创建所有 Base Tables
        3. 初始化所有 DataServices
        
        注意：
            - 此方法是幂等的，多次调用只会执行一次
            - 在 __init__ 中会自动调用，通常无需手动调用
        """
        if self._initialized and self._main_db_ready():
            return

        with self._initialize_lock:
            if self._initialized and self._main_db_ready():
                return
            if self._initialized:
                self._initialized = False

            try:
                from core.infra.project_context import ProjectContext

                # 迁移：通过 ProjectContext.config 调用
                db_cfg = ProjectContext.config.load_database_config()
                if str(db_cfg.get("database_type") or "").lower() == "duckdb":
                    from core.infra.db import Db

                    Db.duckdb.worker_pool.wait_for_main_end()

                # 1. 初始化 DatabaseManager（只初始化连接池，不创建表）
                if self.db is not None and getattr(self.db, "_initialized", True) is False:
                    self.db = None
                if self.db is None:
                    if self.is_verbose:
                        logger.info(f"{i('gear')} 初始化 DatabaseManager...")

                    self.db = DatabaseManager(is_verbose=self.is_verbose)
                    self.db.initialize()
                    # 设置为默认实例，便于 DbBaseModel 等自动获取 db
                    DatabaseManager.set_default(self.db)
                else:
                    if self.is_verbose:
                        logger.info(f"{i('gear')} 使用已提供的 DatabaseManager 实例...")

                # 2. 创建所有 Base Tables（业务逻辑）
                if self.db:
                    if self.is_verbose:
                        logger.info(f"{i('gear')} 创建 Base Tables...")
                    self.db.create_all_base_tables()
                elif self.is_verbose:
                    logger.info(f"{i('info')}  只读模式，跳过 Base Tables 创建")

                # 3. 自动发现并缓存表（core/tables -> sys_*，userspace/extensions/tables -> cust_*）
                if self.is_verbose:
                    logger.info(f"{i('gear')} 自动发现表（core/tables + userspace/extensions/tables）...")
                self._discover_tables()

                # 4. 初始化 DataService（跨service协调器）
                if self.is_verbose:
                    logger.info(f"{i('gear')} 初始化 DataService...")
                self.attach_data_service()
                try:
                    self._data_service.index.sync_list_from_config()
                except Exception as e:
                    logger.warning(
                        "sys_data_index_list 配置同步失败（可稍后由 renew 重试）: %s", e
                    )

                self._initialized = True

                if self.is_verbose:
                    logger.info(f"{i('success')} DataManager 初始化完成")

            except Exception as e:
                logger.error(i('error') + " DataManager 初始化失败: %s", e)
                raise

    # ------------------------------------------------------------------
    # Table 发现与注册
    # ------------------------------------------------------------------
    
    def register_table(self, table_folder_path: str, from_core: bool = False) -> Optional[Type[Any]]:
        """
        注册表（从文件夹路径加载，配合 PathManager 发现的目录）。
        
        表文件夹结构：schema.py + model.py，表名取自 schema["name"]。
        
        Args:
            table_folder_path: 表文件夹路径（core/tables/xxx 或 userspace/extensions/tables/xxx）
            from_core: 若为 True 表示来自 core/tables，则 schema["name"] 须以 sys_ 开头，否则跳过。userspace 表须为 cust_{kind}_主题。
        
        Returns:
            Model 类（继承自 DbBaseModel），若校验不通过或加载失败返回 None
        """
        from core.infra.db.contracts import DbBaseModel
        from core.infra.db.contracts import SchemaManager

        try:
            table_folder = Path(table_folder_path)
            if not table_folder.is_absolute():
                table_folder = Path.cwd() / table_folder
            
            if not table_folder.exists() or not table_folder.is_dir():
                logger.error(f"{i('error')} 表文件夹不存在: {table_folder_path}")
                return None
            
            # 1. 加载 schema（仅 schema.py）
            schema_py = table_folder / "schema.py"
            if not schema_py.exists():
                logger.error(f"{i('error')} 表文件夹中未找到 schema.py: {table_folder_path}")
                return None
            if self.db is not None and getattr(self.db, "schema_manager", None) is not None:
                schema = self.db.schema_manager.load_schema_from_python(str(schema_py))
            else:
                db_type = (
                    self.db.config.get("database_type", "postgresql")
                    if self.db is not None
                    else "postgresql"
                )
                schema = SchemaManager(database_type=db_type).load_schema_from_python(
                    str(schema_py)
                )
            if not schema:
                return None

            table_name = schema.get("name")
            if not table_name:
                logger.error(f"{i('error')} schema 中未找到 name: {table_folder_path}")
                return None
            if from_core and not table_name.startswith("sys_"):
                if self.is_verbose:
                    logger.debug(f"{i('skip')}  跳过 core 表（非 sys_ 前缀）: {table_name} ({table_folder_path})")
                return None

            if self.db is not None:
                self.db.register_table(table_name, schema)

            # 2. 查找并加载 model.py
            model_file_path = Discovery.file.find_file(table_folder, "model.py")
            if not model_file_path:
                logger.error(f"{i('error')} 表文件夹中未找到 model.py: {table_folder_path}")
                return None
            
            try:
                model_module = self._load_table_model_module(
                    table_folder=table_folder,
                    model_file_path=str(model_file_path),
                    table_name=str(table_name),
                )
                if model_module is None:
                    logger.error(f"{i('error')} 无法加载模块: {model_file_path}")
                    return None

                model_class = None
                for _, obj in inspect.getmembers(model_module):
                    if (inspect.isclass(obj) and issubclass(obj, DbBaseModel) and obj != DbBaseModel):
                        model_class = obj
                        break
                if model_class is None:
                    logger.error(f"{i('error')} 模块中未找到继承自 DbBaseModel 的类: {model_file_path}")
                    return None
                
                if table_name in self._table_cache and self._table_cache[table_name] != model_class:
                    logger.warning(
                        f"{i('warning')}  覆盖已存在的 Table '{table_name}': "
                        f"{self._table_cache[table_name].__name__} -> {model_class.__name__}"
                    )
                self._table_cache[table_name] = model_class
                if self.is_verbose:
                    logger.info(f"{i('success')} 注册 Table: {table_name} -> {model_class.__name__} ({table_folder_path})")
                return model_class
            except Exception as e:
                logger.error(f"{i('error')} 加载模块失败: {model_file_path}, error={e}")
                return None
        except Exception as e:
            logger.error(f"{i('error')} 注册 Table 失败: {table_folder_path}, error={e}")
            return None

    @staticmethod
    def _load_table_model_module(
        *,
        table_folder: Path,
        model_file_path: str,
        table_name: str,
    ):
        """按表目录加载 model.py，支持 ``from .schema import …``。

        ``spec_from_file_location`` 默认无 package，相对导入会报
        ``attempted relative import with no known parent package``。
        """
        safe = "".join(ch if ch.isalnum() else "_" for ch in str(table_name or "table"))
        pkg = f"_ntq_table_{safe}"
        folder = Path(table_folder)
        pkg_mod = types.ModuleType(pkg)
        pkg_mod.__path__ = [str(folder)]
        sys.modules[pkg] = pkg_mod

        schema_py = folder / "schema.py"
        if schema_py.is_file():
            schema_name = f"{pkg}.schema"
            schema_spec = importlib.util.spec_from_file_location(schema_name, str(schema_py))
            if schema_spec is not None and schema_spec.loader is not None:
                schema_mod = importlib.util.module_from_spec(schema_spec)
                schema_mod.__package__ = pkg
                sys.modules[schema_name] = schema_mod
                schema_spec.loader.exec_module(schema_mod)

        model_name = f"{pkg}.model"
        model_spec = importlib.util.spec_from_file_location(model_name, model_file_path)
        if model_spec is None or model_spec.loader is None:
            return None
        model_mod = importlib.util.module_from_spec(model_spec)
        model_mod.__package__ = pkg
        sys.modules[model_name] = model_mod
        model_spec.loader.exec_module(model_mod)
        return model_mod
    
    def _discover_tables(self):
        """
        配合 PathManager 递归发现 core/tables 与 userspace/extensions/tables 下的表并缓存。
        不依赖目录层级：递归查找所有 schema.py，以其所在目录为表目录并注册。
        - core/tables：仅注册 schema["name"] 以 sys_ 开头的表，否则跳过。
        - userspace/extensions/tables：表名须为 cust_{kind}_主题，kind 见 schema。
        仅在初始化时调用一次，结果缓存在 _table_cache 中。
        """
        def _dirs_with_schema(root: Path) -> set:
            """递归收集包含 schema.py 的目录；跳过路径段以 ``_`` 开头的目录（如 ``_template``）。"""
            found: set = set()
            for schema_py in root.rglob("schema.py"):
                if not schema_py.is_file():
                    continue
                folder = schema_py.parent
                try:
                    rel = folder.relative_to(root)
                except ValueError:
                    continue
                if any(part.startswith("_") for part in rel.parts):
                    continue
                found.add(folder)
            return found

        try:
            # 1. core/tables（仅接受 sys_ 前缀）
            core_tables_dir = ProjectContext.path.get_core_root() / "tables"
            if core_tables_dir.exists():
                for table_folder in sorted(_dirs_with_schema(core_tables_dir)):
                    self.register_table(str(table_folder), from_core=True)

            # 2. userspace：启用 custom 模块 tables/
            from core.infra.module_manager import CONTENT_KIND_TABLES, ModuleManager

            for userspace_tables_dir in ModuleManager.list_content_root_paths(
                CONTENT_KIND_TABLES
            ):
                for table_folder in sorted(_dirs_with_schema(userspace_tables_dir)):
                    self.register_table(str(table_folder), from_core=False)

            if self.is_verbose:
                logger.info(f"{i('success')} 自动发现并缓存了 {len(self._table_cache)} 个表")
        except Exception as e:
            logger.error(f"{i('error')} 自动发现表失败: {e}")
            raise
    
    # ------------------------------------------------------------------
    # Table 访问（基础表 + 自定义表）
    # ------------------------------------------------------------------

    def rediscover_tables(self) -> None:
        """重新扫描 ``core/tables`` 与启用 custom 模块 ``tables/`` 并刷新缓存。

        跨模块请用本方法，勿调用 ``_discover_tables``。
        """
        self._discover_tables()

    def list_tables(self) -> List[str]:
        """已发现并注册的逻辑表名（排序后）。

        供 CLI ``list tables`` 等 catalog 使用；不含未注册的 orphan 物理表。
        """
        return sorted(self._table_cache.keys())

    # ------------------------------------------------------------------
    # Userspace 自定义表用例（脚手架 / 校验 / 物理表；实现在 user_tables）
    # ------------------------------------------------------------------

    @staticmethod
    def scaffold_user_table(
        *,
        key: str,
        module: str,
        kind: str = "data",
        table_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """在指定 custom 模块 ``tables/`` 从模板新建 cust_* 表骨架。拒写 core/tables。"""
        from core.modules.data_manager.core.user_tables import UserTableOps

        return UserTableOps.scaffold(
            key=key, module=module, kind=kind, table_name=table_name
        )

    @staticmethod
    def write_user_table_files(
        *,
        key: str,
        schema_py: str = "",
        model_py: str = "",
    ) -> Dict[str, Any]:
        """覆盖已有 userspace 表的 schema.py / model.py（至少一份）。"""
        from core.modules.data_manager.core.user_tables import UserTableOps

        return UserTableOps.write_files(
            key=key, schema_py=schema_py, model_py=model_py
        )

    def validate_user_table(self, *, key: str) -> Dict[str, Any]:
        """校验 userspace 表并 ``register_table``；不建物理表。"""
        from core.modules.data_manager.core.user_tables import UserTableOps

        return UserTableOps.validate(self, key=key)

    def ensure_user_table(self, *, key: str) -> Dict[str, Any]:
        """校验通过后为 cust_* 调用 Model.create_table()。sys_* 拒绝。"""
        from core.modules.data_manager.core.user_tables import UserTableOps

        return UserTableOps.ensure_physical(self, key=key)

    def describe_table(self, *, table_name: str) -> Dict[str, Any]:
        """只读表 schema 摘要（sys_/cust_ 均可读）。"""
        from core.modules.data_manager.core.user_tables import UserTableOps

        return UserTableOps.describe(self, table_name=table_name)

    def list_tables_by_owner(self, *, owner: str = "all") -> Dict[str, Any]:
        """按 owner 过滤 ``list_tables``（all / sys / cust）。"""
        from core.modules.data_manager.core.user_tables import UserTableOps

        return UserTableOps.list_names(self, owner=owner)

    def export_adj_factor_events_csv(
        self,
        *,
        base_date: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        file_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """导出 ``sys_data_adj_factor_events`` 到 CSV；返回 path / rows / 区间。"""
        import os

        from core.modules.data_manager.base_tables import BaseTableNames

        adj_name = BaseTableNames.ADJ_FACTOR_EVENTS.value
        adj = self.get_table(adj_name)
        if adj is None:
            return {
                "ok": False,
                "error": f"表未注册: {adj_name}",
                "path": "",
                "rows": 0,
            }
        resolved_start = (
            str(start_date).replace("-", "")[:8]
            if start_date
            else adj.get_min_event_date()
        )
        end = end_date or adj.get_max_event_date()
        if file_path:
            out = str(file_path)
        elif base_date and not end_date and start_date is None:
            file_name = adj.get_current_quarter_csv_name(base_date=base_date)
            out = os.path.join(adj.csv_dir, file_name)
        else:
            out = os.path.join(
                adj.csv_dir,
                f"adj_factor_events_{resolved_start or 'earliest'}_{end or 'latest'}.csv",
            )
        rows = adj.export_to_csv(
            file_path=out, start_date=start_date, end_date=end_date
        )
        return {
            "ok": True,
            "path": out,
            "rows": int(rows),
            "start": resolved_start or "",
            "end": str(end or ""),
        }

    def get_table(self, table_name: str) -> Any:
        """
        按实际表名取 Model 实例（公开；表名经 discovery 注册）。

        Args:
            table_name: 实际表名，如 ``sys_data_stock_list``。

        Returns:
            Model 实例；未注册则 ``None``。
        """
        model_class = self._table_cache.get(table_name)

        if not model_class:
            logger.warning(f"{i('warning')}  表 '{table_name}' 没有对应的 Model 类（可能未注册）")
            return None

        return model_class()

    def get_physical_table_name(self, logical_name: str) -> str:
        """
        返回逻辑表在当前数据库下的“物理表名”（用于直接写 SQL 时使用）。

        - PostgreSQL: 使用 pgsql_schema.table_name
        - MySQL: 暂时返回逻辑名本身
        """
        # 先获取 Model，看表是否已注册
        model = self.get_table(logical_name)
        if not model:
            raise ValueError(f"Unknown table: {logical_name}")

        db_type = self.db.config.get("database_type", "postgresql")

        if db_type == "postgresql":
            pg_cfg = self.db.config.get("postgresql", {})
            pg_schema = pg_cfg.get("pgsql_schema", "public")
            return f"{pg_schema}.{model.table_name}"

        # MySQL：目前直接返回逻辑名；后续如有表名前缀等需求再扩展
        return logical_name

    @staticmethod
    def normalize_delist_date(raw: Any) -> Optional[str]:
        """将源数据中的占位退市日（0 / 0.0）视为未退市；跨模块入口。"""
        from core.modules.data_manager.contracts import normalize_delist_date

        return normalize_delist_date(raw)

    @staticmethod
    def register_calendar_real_world_fetcher(fetcher) -> None:
        """
        注入日历 real-world 网络探测（通常由 DataSource 注册）。

        DM 不 import DS；组合根把 ``Callable[[], tuple[date, provider] | None]`` 注入 CalendarService。
        """
        from core.modules.data_manager.core.data_services.calendar.calendar_service import (
            CalendarService,
        )

        CalendarService.register_real_world_fetcher(fetcher)

    def attach_data_service(self) -> Any:
        """绑定 / 重建 DataService（worker 子进程、DuckDB pool resume）。勿 deep-import DataService。"""
        from core.modules.data_manager.core.data_services import DataService

        self._data_service = DataService(self)
        return self._data_service

    def _main_db_ready(self) -> bool:
        """主库句柄仍可查询。setup / ProcessPool 释放后为 False。"""
        db = getattr(self, "db", None)
        if db is None:
            return False
        initialized = getattr(db, "_initialized", None)
        if initialized is None:
            return True
        return bool(initialized)

    def bind_as_default_instance(self) -> None:
        """DuckDB pool resume 后把本实例挂回进程单例（供 infra duck-type 调用）。"""
        DataManager._instance = self

    @classmethod
    def bind_prepared_database(
        cls, db: DatabaseManager, *, is_verbose: bool = False
    ) -> "DataManager":
        """用已经连好的 DatabaseManager 建本进程门面。

        不走 ``initialize``：不建表、不等待主进程 DuckDB、不同步指数列表。
        回测 worker 的只读连接用这条路径。
        """
        dm = super().__new__(cls)
        dm.is_verbose = is_verbose
        dm.db = db
        dm._initialized = False
        dm._table_cache = {}
        dm._data_service = None
        engine = getattr(db, "engine", None)
        restore_engine = engine is not None and hasattr(engine, "_initialized")
        if restore_engine:
            engine._initialized = False
        dm._discover_tables()
        dm.attach_data_service()
        dm._initialized = True
        if restore_engine:
            engine._initialized = True
        dm.bind_as_default_instance()
        return dm

    @classmethod
    def ensure_duckdb_pool_holder_resolver(cls) -> None:
        """向 infra.db 注册 holder 解析，避免 infra import DataManager。"""
        from core.infra.db import Db

        def _resolve(*, allow_create: bool = False):
            inst = cls.get_instance()
            if inst is not None:
                return inst
            if allow_create:
                return cls(is_verbose=False)
            return None

        Db.duckdb.worker_pool.set_holder_resolver(_resolve)

    @classmethod
    def ensure_restored_after_worker_pool(cls, data_mgr: Optional[Any] = None) -> Any:
        """ProcessPool / 中断后恢复主进程 DM + DB（应用层入口）。"""
        cls.ensure_duckdb_pool_holder_resolver()
        from core.infra.db import Db

        return Db.duckdb.worker_pool.ensure_holder_restored(data_mgr)

    # ------------------------------------------------------------------
    # DataService 属性访问
    # ------------------------------------------------------------------
    
    @property
    def stock(self):
        """
        股票数据服务（属性访问）
        
        Returns:
            StockService 实例
        """
        if not self._data_service:
            raise RuntimeError("DataManager 未初始化，请先调用 initialize()")
        return self._data_service.stock
    
    @property
    def calendar(self):
        """
        日期服务（属性访问）
        
        Returns:
            CalendarService 实例
        """
        if not self._data_service:
            raise RuntimeError("DataManager 未初始化，请先调用 initialize()")
        return self._data_service.calendar
    
    @property
    def index(self):
        """
        指数配置同步服务（属性访问；业务行读走 data_contract）
        
        Returns:
            IndexService 实例
        """
        if not self._data_service:
            raise RuntimeError("DataManager 未初始化，请先调用 initialize()")
        return self._data_service.index

    @property
    def db_cache(self):
        """
        数据库缓存服务（属性访问）
        
        Returns:
            DbCacheService 实例
        """
        if not self._data_service:
            raise RuntimeError("DataManager 未初始化，请先调用 initialize()")
        return self._data_service.db_cache

    @property
    def backup_restore(self):
        """
        跨表备份与恢复服务（属性访问）

        Returns:
            BackupAndRestoreService 实例
        """
        if not self._data_service:
            raise RuntimeError("DataManager 未初始化，请先调用 initialize()")
        return self._data_service.backup_restore
    
    @property
    def service(self):
        """
        跨 service 协调器（属性访问），提供 data_mgr.stock / macro / calendar 等统一入口。

        Returns:
            DataService 实例
        """
        if not self._data_service:
            raise RuntimeError("DataManager 未初始化，请先调用 initialize()")
        return self._data_service