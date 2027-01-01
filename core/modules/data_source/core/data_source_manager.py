from typing import Dict, Any, List, Tuple, Optional, Sequence
from pathlib import Path
import logging
import time



from core.modules.data_manager import DataManager
from core.modules.data_source.core.base_class.base_provider import BaseProvider
from core.modules.data_source.core.data_class.handler_mapping import HandlerMapping
from core.modules.data_source.core.execution_scheduler import DataSourceExecutionScheduler
from core.modules.data_source.const import RESERVED_DEPENDENCY_KEYS
from core.modules.data_source.core.service.manager_helper import DataSourceManagerHelper
from core.modules.data_source.core.service.provider_helper import DataSourceProviderHelper
from core.modules.data_source.core.base_class.base_handler import BaseHandler, format_run_seconds
from core.modules.data_source.core.service.run_status import RunStatus, call_with_status
from core.modules.data_source.core.data_class.config import DataSourceConfig
from core.modules.data_source.core.data_class.error import DataSourceConfigError
from core.infra.discovery import Discovery


logger = logging.getLogger(__name__)


class DataSourceManager:
    """
    DataSource Manager class
    """
    def __init__(self):
        """初始化 DataSource Manager。"""
        self._all_valid_configs_cache: Dict[str, DataSourceConfig] = {}
        self._all_valid_handlers_cache: Dict[str, Any] = {}

        self._execution_scheduler = DataSourceExecutionScheduler()
        DataSourceManager.ensure_calendar_real_world_fetcher_registered()

    def renew(
        self,
        table_name: Optional[str] = None,
        *,
        force: bool = False,
        progress_id: Optional[str] = None,
    ) -> None:
        """
        按配置 renew 数据（CLI / 脚本统一入口）。

        Args:
            table_name: 绑定表名（如 ``sys_data_stock_klines``）或 data source key（如 ``stock_klines``）。
                ``None`` 表示所有 ``is_enabled`` 的数据源。
            force: 强制 refresh：从会员权益起点重拉，跳过日缓存。
            progress_id: 这次任务的进度文件名。不传则按时间生成。
        """
        if table_name:
            key = self.resolve_renew_target(table_name)
            self.execute(sources=(key,), force=force, progress_id=progress_id)
            return
        self.execute(sources=None, force=force, progress_id=progress_id)

    def sources_needing_renew(self) -> List[str]:
        """按依赖顺序返回当前需要更新的数据源。已经跟上的不在里面。

        一键 / agent 批量续传只含内置源；自定义源走设置页强制更新。
        ``ONE_CLICK_ALWAYS_RENEW_KEYS``（如 ``adj_factor_event``）在启用且有
        config 时始终纳入。复权事件稀疏，一键更新仍会再查一遍滚动窗。
        """
        from core.modules.data_manager import DataManager
        from core.modules.data_source.const import ONE_CLICK_ALWAYS_RENEW_KEYS
        from core.modules.data_source.core.service.run_status import ordered_source_keys

        self._flush_cache()
        mappings = self._discover_mappings()
        enabled = mappings.get_enabled()
        builtin = self.builtin_source_keys()
        dm = DataManager.get_instance()
        if dm is None:
            dm = DataManager(is_verbose=False)
        if not getattr(dm, "_initialized", False):
            dm.initialize()
        needed: List[str] = []
        for key in ordered_source_keys(enabled):
            if key not in builtin:
                continue
            cfg = self._discover_config(key)
            if cfg is None:
                continue
            if key in ONE_CLICK_ALWAYS_RENEW_KEYS:
                needed.append(key)
                continue
            status, _, _ = self.evaluate_update_status(
                source_key=key,
                config=cfg,
                mappings=mappings,
                data_manager=dm,
            )
            if status == "needs_update":
                needed.append(key)
        return needed

    def resolve_renew_target(self, table_or_source: str) -> str:
        """
        将表名或 data source key 解析为 mapping 中的 data source key。

        Raises:
            ValueError: 未启用或不存在。
        """
        name = str(table_or_source or "").strip()
        if not name:
            raise ValueError("table_name 不能为空")

        self._flush_cache()
        mappings = self._discover_mappings()
        enabled = mappings.get_enabled()
        if name in enabled:
            return name

        for key in enabled:
            cfg = self._discover_config(key)
            if cfg and cfg.get_table_name() == name:
                return key

        raise ValueError(
            f"未找到表或数据源: {name}\n{self.format_renew_targets_help()}"
        )

    def task_catalog(self, *, force: bool = False) -> List[Dict[str, Any]]:
        """任务栏清单：依赖顺序、表名、展示名、更新模式。不含接口配置。"""
        from core.modules.data_source.core.catalog.display_names import resolve_display_name
        from core.modules.data_source.core.service.run_status import ordered_source_keys

        self._flush_cache()
        mappings = self._discover_mappings()
        enabled = mappings.get_enabled()
        rows: List[Dict[str, Any]] = []
        for index, key in enumerate(ordered_source_keys(enabled), start=1):
            cfg = self._discover_config(key)
            if force:
                mode = "refresh"
            elif cfg is not None:
                mode = cfg.get_renew_mode().value
            else:
                mode = ""
            rows.append(
                {
                    "order": index,
                    "source": key,
                    "table": str(cfg.get_table_name() if cfg else ""),
                    "name": resolve_display_name(key),
                    "mode": mode,
                }
            )
        return rows

    def list_renew_targets(self) -> List[Dict[str, str]]:
        """已启用 renew 目标：``source``（key）与 ``table``（绑定表名）。"""
        self._flush_cache()
        mappings = self._discover_mappings()
        rows: List[Dict[str, str]] = []
        for key in sorted(mappings.get_enabled().keys()):
            cfg = self._discover_config(key)
            rows.append(
                {
                    "source": key,
                    "table": str(cfg.get_table_name() if cfg else ""),
                }
            )
        return rows

    @classmethod
    def format_renew_targets_help(cls) -> str:
        """格式化 renew 可选表名，供 CLI 报错提示。"""
        mgr = cls()
        lines = ["可选表名 / data source key："]
        for row in mgr.list_renew_targets():
            table = row.get("table") or "?"
            source = row.get("source") or "?"
            if table == source:
                lines.append(f"  - {table}")
            else:
                lines.append(f"  - {table}  (source: {source})")
        return "\n".join(lines)

    def execute(
        self,
        sources: Optional[Sequence[str]] = None,
        *,
        force: bool = False,
        progress_id: Optional[str] = None,
    ):
        """
        执行数据源：发现 mapping/config/handler → 按依赖顺序执行。

        对外推荐 ``renew(table_name=..., force=...)``；本方法供多源或内部调度。

        Args:
            sources: 仅执行这些 data source key；``None`` 表示全部已启用。
            force: 强制全量重拉（见 ``renew``）。
            progress_id: 这次任务的进度文件名。不传则按时间生成。

        是否写库由各 handler 的 config 顶层 is_dry_run 控制（True 则不执行 DB 写入）。
        """
        self._flush_cache()
        self._ensure_data_manager()
        from core.modules.data_source.core.service.renew_progress import ensure_backfill

        ensure_backfill(self._ensure_data_manager())
        mappings = self._discover_mappings()
        providers = self._discover_providers()
        handler_instances = self._discover_handlers(mappings, providers)
        enabled = set(mappings.get_enabled().keys())
        by_key = {h.get_key(): h for h in handler_instances if h.get_key()}

        if force:
            self._clear_force_refresh_caches(sources, enabled)

        if sources:
            keys = tuple(str(k).strip() for k in sources if str(k).strip())
            unknown = [k for k in keys if k not in enabled]
            if unknown:
                raise ValueError(
                    f"未知或未启用的 data source: {unknown}；可选: {sorted(enabled)}"
                )
            self._execute_source_subset(
                keys, mappings, by_key, force=force, progress_id=progress_id
            )
            return

        self._execution_scheduler.run(
            handler_instances, mappings, force=force, progress_id=progress_id
        )

    def _clear_force_refresh_caches(
        self,
        sources: Optional[Sequence[str]],
        enabled: set,
    ) -> None:
        """强制刷新时清理会短路 API 的 sys_cache_kv 项。"""
        run_list = sources is None or "stock_list" in set(sources or ())
        if not run_list or "stock_list" not in enabled:
            return
        try:
            dm = DataManager.get_instance()
            if dm and dm.db_cache:
                dm.db_cache.delete("stock_list_last_update")
                logger.info("force_refresh：已清除 stock_list 日缓存")
        except Exception as e:
            logger.warning("force_refresh：清除 stock_list 缓存失败: %s", e)

    def _execute_source_subset(
        self,
        keys: Tuple[str, ...],
        mappings: HandlerMapping,
        by_key: Dict[str, BaseHandler],
        *,
        force: bool,
        progress_id: Optional[str] = None,
    ) -> None:
        """只执行指定 data source；依赖从缓存或 DB 注入。"""
        from core.modules.data_source.core.reserved_dependencies import resolve_reserved_dependency

        missing = [k for k in keys if k not in by_key]
        if missing:
            reasons = getattr(self, "_handler_skip_reasons", {})
            detail = [reasons[k] for k in missing if reasons.get(k)]
            if detail:
                raise ValueError("；".join(detail))
            raise ValueError(f"Handler 未就绪: {missing}")

        self._ensure_data_manager()

        scheduler = self._execution_scheduler
        scheduler.mappings = mappings

        need_list = any(
            "stock_list" in mappings.get_depend_on_data_source_names(k)
            for k in keys
        )
        if need_list and "stock_list" not in keys:
            from core.modules.data_contract import ContractIssuer
            from core.modules.data_contract.contracts import DATA_KEY

            contract = ContractIssuer.issue(DATA_KEY.STOCK_LIST, fill_in_data=True)
            raw = contract.get_data() if contract.is_loaded else None
            rows = list(raw) if isinstance(raw, list) else []
            scheduler._dependency_cache["stock_list"] = rows
            suffix = "（样本）" if DataManager.sample_universe.is_active() else ""
            logger.info("从 DB 注入 stock_list 依赖：%s 只%s", len(rows), suffix)

        need_sw = any(
            "sw_industry" in mappings.get_depend_on_data_source_names(k)
            for k in keys
        )
        if need_sw and "sw_industry" not in keys:
            # 分类树已在 sys_data_sw_industry。单独 renew 日线时不再重拉分类。
            try:
                from core.modules.data_contract import ContractIssuer
                from core.modules.data_contract.contracts import DATA_KEY

                contract = ContractIssuer.issue(
                    DATA_KEY.SW_INDUSTRY_LIST, fill_in_data=True
                )
                raw = contract.get_data() if contract.is_loaded else None
                rows = list(raw) if isinstance(raw, list) else []
            except Exception:
                rows = []
            scheduler._dependency_cache["sw_industry"] = rows
            logger.info("从 DB 注入 sw_industry 依赖：%s 条", len(rows))

        handlers_for_topo = [by_key[k] for k in keys]
        if need_list and "stock_list" not in keys and "stock_list" in by_key:
            handlers_for_topo = [by_key["stock_list"]] + handlers_for_topo
        if need_sw and "sw_industry" not in keys and "sw_industry" in by_key:
            handlers_for_topo = [by_key["sw_industry"]] + handlers_for_topo

        sorted_all = scheduler._preprocess(handlers_for_topo)
        sorted_handlers = [h for h in sorted_all if h.get_key() in keys]

        preserved = {}
        if need_list and "stock_list" not in keys:
            preserved["stock_list"] = scheduler._dependency_cache.get("stock_list")
        if need_sw and "sw_industry" not in keys:
            preserved["sw_industry"] = scheduler._dependency_cache.get("sw_industry")
        scheduler._dependency_cache.clear()
        for dep_name, dep_value in preserved.items():
            if dep_value is not None:
                scheduler._dependency_cache[dep_name] = dep_value
        scheduler._failed_data_sources.clear()
        run_status = RunStatus.open(sorted_handlers, force=force)
        scheduler._run_status = run_status
        scheduler.open_progress(sorted_handlers, progress_id)

        total = len(sorted_handlers)
        try:
            for idx, handler in enumerate(sorted_handlers):
                key = handler.get_key()
                mode = handler.renew_mode_label(force=force)
                started = time.perf_counter()
                print(f"执行数据源 [{idx + 1}/{total}]: {key} - 执行模式：{mode}", flush=True)
                logger.info("执行数据源 [%s/%s]: %s 执行模式：%s", idx + 1, total, key, mode)
                scheduler.begin_source(key)
                try:
                    deps: Dict[str, Any] = {}
                    for dep_name in mappings.get_depend_on_data_source_names(key):
                        if dep_name in RESERVED_DEPENDENCY_KEYS:
                            deps[dep_name] = resolve_reserved_dependency(dep_name)
                        elif dep_name in scheduler._dependency_cache:
                            deps[dep_name] = scheduler._dependency_cache[dep_name]
                        else:
                            raise ValueError(f"依赖未就绪: {key} -> {dep_name}（请先执行 {dep_name}）")
                    if force:
                        deps["_execution"] = {"force_refresh": True}
                    handler.context["retain_results"] = mappings.is_dependency_for_downstream(key)
                    result = call_with_status(
                        run_status,
                        handler,
                        lambda handler=handler, deps=deps: handler.execute(deps),
                    )
                    if mappings.is_dependency_for_downstream(key):
                        if result and "data" in result:
                            scheduler._dependency_cache[key] = result["data"]
                    total_s = time.perf_counter() - started
                    timing = getattr(handler, "_last_run_timing", None) or {}
                    execute_s = timing.get("execute", total_s)
                    print(
                        f"完成: {key}，执行耗时：{format_run_seconds(execute_s)}，"
                        f"总任务耗时：{format_run_seconds(total_s)}",
                        flush=True,
                    )
                    logger.info(
                        "完成: %s，执行耗时：%s，总任务耗时：%s",
                        key,
                        format_run_seconds(execute_s),
                        format_run_seconds(total_s),
                    )
                    scheduler.finish_source(key)
                except Exception as exc:
                    scheduler.fail_source(key, exc)
                    raise

            scheduler._retry_failed_data_sources()
            scheduler.close_progress()
        except Exception as exc:
            scheduler.fail_progress(exc)
            raise

    def _flush_cache(self):
        self._all_valid_configs_cache.clear()
        self._all_valid_handlers_cache.clear()

    def _discover_mappings(self) -> HandlerMapping:
        """合并启用 custom 模块的 ``data_source/mapping.py``；先出现的 key 胜出。"""
        from core.infra.module_manager import CONTENT_KIND_DATA_SOURCE, ModuleManager

        merged: Dict[str, Any] = {}
        for root in ModuleManager.list_content_root_paths(CONTENT_KIND_DATA_SOURCE):
            mapping_path = root / "mapping.py"
            if not mapping_path.is_file():
                continue
            part = DataSourceManagerHelper.discover_mappings(mapping_path)
            if not isinstance(part, dict):
                continue
            for key, value in part.items():
                if key not in merged:
                    item = dict(value)
                    item["_content_root"] = str(root)
                    merged[key] = item
        return HandlerMapping(data_sources=merged)


    def _ensure_data_manager(self) -> DataManager:
        """表结构要从 DataManager 读。单例还没建好时先等它初始化完。"""
        dm = DataManager.get_instance()
        if dm is None:
            dm = DataManager(is_verbose=False)
        if not getattr(dm, "_initialized", False):
            dm.initialize()
        return dm

    def _discover_handlers(self, mappings: HandlerMapping, providers: Dict[str, BaseProvider]) -> List[BaseHandler]:
        handler_instances = []
        self._handler_skip_reasons = {}

        for data_source_key in mappings.get_enabled().keys():
            config = self._discover_config(data_source_key)
            if config is None:
                reason = f"{data_source_key}：没有找到 settings"
                logger.error("Data source %s", reason)
                self._handler_skip_reasons[data_source_key] = reason
                continue

            schema = self._get_schema_for_handler(config)
            if not schema:
                table_name = config.get_table_name() or ""
                reason = f"{data_source_key}：无法加载表 {table_name} 的结构"
                logger.error("Data source %s", reason)
                self._handler_skip_reasons[data_source_key] = reason
                continue

            handler_cls = self._discover_handler(data_source_key, mappings)
            if not handler_cls:
                reason = f"{data_source_key}：没有找到 handler"
                logger.error("Data source %s", reason)
                self._handler_skip_reasons[data_source_key] = reason
                continue

            handler_instance = DataSourceManagerHelper.create_handler_instance(
                handler_cls,
                data_source_key,
                schema,
                config,
                providers,
                mappings.get_depend_on_data_source_names(data_source_key),
            )
            if not handler_instance:
                reason = f"{data_source_key}：handler 创建失败"
                logger.error("Data source %s", reason)
                self._handler_skip_reasons[data_source_key] = reason
                continue

            handler_instances.append(handler_instance)

        return handler_instances

    def _get_schema_for_handler(self, config: DataSourceConfig) -> Dict[str, Any]:
        """
        根据 config 的顶层 table 从 DataManager 加载表 schema（dict）。
        """
        table_name = config.get_table_name()
        if not table_name:
            return None
        try:
            data_manager = self._ensure_data_manager()
            model = data_manager.get_table(table_name)
            if not model:
                data_manager.rediscover_tables()
                model = data_manager.get_table(table_name)
            if not model:
                logger.warning(f"表 '{table_name}' 未注册，无法加载 schema")
                return None
            return model.load_schema()
        except Exception as e:
            logger.warning(f"加载表 schema 失败 table={table_name}: {e}")
            return None

    def _discover_config(self, data_source_key: str) -> Any:
        """
        发现并加载指定数据源的配置。仅支持 settings.py，其中必须定义 settings 字典。

        支持递归查找：
        1. 首先尝试 handlers/{data_source_key}/settings.py
        2. 找不到则递归搜索 handlers 下含该 key 的目录
        """
        if data_source_key in self._all_valid_configs_cache:
            return self._all_valid_configs_cache[data_source_key]

        # 只在这份登记所在的内容根里找 settings.py
        config_dict: Dict[str, Any] = {}
        config_path: Optional[Path] = None
        ds_root = self._content_root_for_source(data_source_key)
        if ds_root is not None:
            candidate = ds_root / "handlers" / data_source_key / "settings.py"
            if candidate.is_file():
                config_path = candidate
                config_dict = DataSourceManagerHelper.load_config_from_py(config_path)
            if not config_dict:
                config_path = self._find_config_recursively(ds_root, data_source_key)
                if config_path:
                    config_dict = DataSourceManagerHelper.load_config_from_py(config_path)
        
        if not config_dict:
            logger.info(f"Data source {data_source_key} 未找到或无法加载 settings.py，跳过")
            return None

        try:
            config = DataSourceConfig.from_dict(config_dict, data_source_key)
        except DataSourceConfigError as e:
            logger.error(f"Data source {data_source_key} 配置错误: {e}")
            return None

        self._all_valid_configs_cache[data_source_key] = config
        return config
    
    def _content_root_for_source(self, data_source_key: str) -> Optional[Path]:
        """这份数据源登记所在的内容根。同名时先出现的根胜出。"""
        from core.infra.module_manager import CONTENT_KIND_DATA_SOURCE, ModuleManager

        for ds_root in ModuleManager.list_content_root_paths(CONTENT_KIND_DATA_SOURCE):
            mapping_path = ds_root / "mapping.py"
            if not mapping_path.is_file():
                continue
            part = DataSourceManagerHelper.load_mapping_from_py(mapping_path)
            if isinstance(part, dict) and data_source_key in part:
                return ds_root
        return None

    def _find_config_recursively(
        self, ds_root: Path, data_source_key: str
    ) -> Optional[Path]:
        """在这一份内容根的 handlers 树中按目录名 key 定位 settings.py。"""
        handlers_dir = ds_root / "handlers"
        if not handlers_dir.is_dir():
            return None
        return Discovery.file.find_in_tree(
            handlers_dir, data_source_key, "settings.py"
        )


    def _discover_handler(
        self,
        data_source_key: str,
        mappings: HandlerMapping,
    ) -> Any:
        """
        基于 mapping 信息、Schema 和 Config 实例化具体的 Handler。

        步骤大纲：
        1. 从 self.mappings 中读取 handler 路径（支持简化格式）
        2. 使用 DataSourceManagerHelper._normalize_handler_path 标准化为完整模块路径
        3. 动态 import 模块并获取 Handler 类
        4. 使用 (data_source_key, schema, config) 构造 Handler 实例
        5. 返回 Handler 实例，并写入缓存
        """
        # 简单缓存：同一 data_source_key 只创建一次实例
        if data_source_key in self._all_valid_handlers_cache:
            return self._all_valid_handlers_cache[data_source_key]

        handler_info = mappings.get_handler_info(data_source_key)
        handler_cls = DataSourceManagerHelper.find_handler_class_from_mappings(handler_info, data_source_key)

        if not DataSourceManagerHelper.is_valid_handler(handler_cls):
            return None

        self._all_valid_handlers_cache[data_source_key] = handler_cls
        return handler_cls

    def _discover_providers(self) -> Dict[str, BaseProvider]:
        """
        发现并实例化可用的 Provider。

        约定：
        - 这里不做按 data_source 过滤，直接把当前项目中能发现的 Provider 全部注册好；
        - 步骤由多个 helper 函数组成，便于阅读整体流程；
        - 后续 handler/helper 可以根据需要从 self.providers 中按名称取用。
        """
        # 1. 发现所有 Provider 类
        provider_classes = DataSourceProviderHelper.discover_provider_classes()

        providers: Dict[str, BaseProvider] = {}

        # 2. 实例化所有 Provider（认证配置由 BaseProvider 自动处理）
        for provider_name, provider_class in provider_classes.items():
            instance = DataSourceProviderHelper.create_provider_instance(provider_name, provider_class)
            if instance is not None:
                providers[provider_name] = instance

        return providers

    @staticmethod
    def get_data_end_meta(data_manager=None) -> Dict[str, Any]:
        """数据截断 / 有效结束日摘要（供 scan UI / catalog）。"""
        from core.modules.data_source.core.catalog.freshness_probe import get_data_end_meta

        return get_data_end_meta(data_manager)

    @staticmethod
    def resolve_freshness_end_date(data_manager=None) -> str:
        """有效 freshness 结束日（真实日历；不读 assumed）。"""
        from core.modules.data_source.core.catalog.freshness_probe import (
            _resolve_freshness_end_date,
        )

        return _resolve_freshness_end_date(data_manager)

    @staticmethod
    def get_data_end_meta_light() -> Dict[str, Any]:
        """仅 ``data.json`` 截断元数据（不查库）。"""
        from core.modules.data_source.core.catalog.freshness_probe import (
            get_data_end_meta_light,
        )

        return get_data_end_meta_light()

    @staticmethod
    def get_provider(provider_name: str, config: Optional[Dict[str, Any]] = None):
        """按名取 Provider 实例。"""
        return DataSourceProviderHelper.get_provider(provider_name, config)

    @staticmethod
    def fetch_real_world_latest_completed_trading_date() -> Optional[Tuple[str, str]]:
        """新浪 → 东财探测真实世界最新已完成交易日；失败返回 None。"""
        from core.modules.data_source.core.service.real_world_trading_date import (
            fetch_real_world_latest_completed_trading_date,
        )

        return fetch_real_world_latest_completed_trading_date()

    @staticmethod
    def ensure_calendar_real_world_fetcher_registered() -> None:
        """把网络探测注入 DataManager.CalendarService（幂等；打破 DM↔DS 循环依赖）。"""
        from core.modules.data_manager import DataManager

        DataManager.register_calendar_real_world_fetcher(
            DataSourceManager.fetch_real_world_latest_completed_trading_date
        )

    @staticmethod
    def discover_provider_classes() -> Dict[str, Any]:
        """发现全部 Provider 类（UI catalog）。"""
        return DataSourceProviderHelper.discover_provider_classes()

    @staticmethod
    def evaluate_update_status(*, source_key, config, mappings, data_manager):
        from core.modules.data_source.core.catalog.freshness_probe import (
            evaluate_update_status,
        )

        return evaluate_update_status(
            source_key=source_key,
            config=config,
            mappings=mappings,
            data_manager=data_manager,
        )

    @staticmethod
    def summarize_provider_auth(providers, provider_classes):
        from core.modules.data_source.core.catalog.provider_probe import (
            summarize_provider_auth,
        )

        return summarize_provider_auth(providers, provider_classes)

    @staticmethod
    def min_rate_limit_per_minute(apis, provider_classes):
        from core.modules.data_source.core.catalog.provider_probe import (
            min_rate_limit_per_minute,
        )

        return min_rate_limit_per_minute(apis, provider_classes)

    @staticmethod
    def builtin_source_keys():
        from core.modules.data_source.core.catalog.builtin_keys import BUILTIN_SOURCE_KEYS

        return BUILTIN_SOURCE_KEYS

    @staticmethod
    def default_display_names() -> Dict[str, str]:
        """Built-in source keys → display names for the current language."""
        from core.modules.data_source.core.catalog.display_names import (
            localized_display_names,
        )

        return localized_display_names()

    def discover_mappings(self):
        """公开映射发现（原 ``_discover_mappings``）。"""
        return self._discover_mappings()

    def discover_config(self, data_source_key: str) -> Any:
        """公开配置发现（原 ``_discover_config``）。"""
        return self._discover_config(data_source_key)

    @staticmethod
    def fetch_catalog_page(page: int, limit: int):
        """UI 数据源列表页：``(items, total, data_end)``。"""
        from core.modules.data_source.core.catalog.ui_catalog import (
            fetch_data_source_catalog_page,
        )

        return fetch_data_source_catalog_page(page, limit)

    @staticmethod
    def fetch_freshness(source_names=None):
        """UI 懒加载新鲜度：``({source: status_fields}, data_end)``。"""
        from core.modules.data_source.core.catalog.ui_catalog import (
            fetch_data_source_freshness,
        )

        return fetch_data_source_freshness(source_names)

    @staticmethod
    def read_renew_ui_status(progress_id: str = "") -> Dict[str, Any]:
        """Renew UI：最近任务栏 + Progress 投影（不含 JobPipeline 壳）。"""
        from core.modules.data_source.core.service.renew_ui import read_renew_ui_status

        return read_renew_ui_status(progress_id)

    @staticmethod
    def read_renew_ui_tasks():
        """Renew UI 任务栏字段。"""
        from core.modules.data_source.core.service.renew_ui import read_renew_ui_tasks

        return read_renew_ui_tasks()

    @staticmethod
    def read_renew_ui_progress(progress_id: str = "") -> Dict[str, Any]:
        """Renew UI Progress 投影。"""
        from core.modules.data_source.core.service.renew_ui import read_renew_ui_progress

        return read_renew_ui_progress(progress_id)

    @staticmethod
    def clear_finished_runs(parent: Optional[Path] = None) -> List[str]:
        """删掉已结束的运行目录；返回被删目录名。正在跑的那次留下。"""
        from core.modules.data_source.core.service.run_status import clear_finished_runs

        return clear_finished_runs(parent=parent)

    # ------------------------------------------------------------------
    # Userspace handler 用例（脚手架 / 写文件 / mapping / 校验）
    # ------------------------------------------------------------------

    @staticmethod
    def scaffold_user_handler(
        *,
        key: str,
        module: str = "",
        hooks_class_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """从模板新建 handler 骨架。默认写 ``extension/data_source/handlers``；指定 custom 模块时写 ``core/data_source/handlers``。"""
        from core.modules.data_source.core.user_handlers import DataSourceHandlerOps

        return DataSourceHandlerOps.scaffold(
            key=key, module=module, hooks_class_name=hooks_class_name
        )

    @staticmethod
    def write_user_handler_files(
        *,
        key: str,
        handler_py: str = "",
        settings_py: str = "",
    ) -> Dict[str, Any]:
        """覆盖已有 userspace handler 的 handler.py / settings.py（至少一份）。"""
        from core.modules.data_source.core.user_handlers import DataSourceHandlerOps

        return DataSourceHandlerOps.write_files(
            key=key, handler_py=handler_py, settings_py=settings_py
        )

    @staticmethod
    def apply_mapping_entry(
        *,
        key: str,
        handler: str,
        module: str = "",
        is_enabled: bool = True,
        depends_on: Optional[Sequence[str]] = None,
        weight: Optional[int] = None,
    ) -> Dict[str, Any]:
        """写入 ``mapping.py`` 的 ``DATA_SOURCES[key]``。默认 ``extension/data_source``；指定 custom 模块时写该模块 ``core/data_source``。"""
        from core.modules.data_source.core.user_handlers import DataSourceHandlerOps

        return DataSourceHandlerOps.apply_mapping_entry(
            key=key,
            handler=handler,
            module=module,
            is_enabled=is_enabled,
            depends_on=depends_on,
            weight=weight,
        )

    @staticmethod
    def validate_user_handler(*, key: str) -> Dict[str, Any]:
        """校验 mapping + settings + handler 类 + 绑定表；不执行 renew。"""
        from core.modules.data_source.core.user_handlers import DataSourceHandlerOps

        return DataSourceHandlerOps.validate(key=key)

 