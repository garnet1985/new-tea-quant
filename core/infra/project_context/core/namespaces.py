"""命名空间 API - 提供清晰的命名空间访问方式"""
from typing import Dict, Any, Optional, Set, List, Callable, Union
from pathlib import Path
import json

from core.infra.project_context.contracts import (
    DATA_PACKAGE_KINDS,
    DEFAULT_DUCKDB_DOMAINS,
    DUCKDB_DOMAIN_FILES,
    DiscoveredConfig,
    MEMBERSHIP_TOKEN_FILE_NAME,
    MergeFn,
    OverridableConfigNotFoundError,
    SUPPORTED_DB_TYPES,
)


class TypesNamespace:
    """与 ``contracts`` 同源的类型与常量挂载点。"""

    OverridableConfigNotFoundError = OverridableConfigNotFoundError
    DiscoveredConfig = DiscoveredConfig
    MergeFn = MergeFn
    DEFAULT_DUCKDB_DOMAINS = DEFAULT_DUCKDB_DOMAINS
    DUCKDB_DOMAIN_FILES = DUCKDB_DOMAIN_FILES
    SUPPORTED_DB_TYPES = SUPPORTED_DB_TYPES
    DATA_PACKAGE_KINDS = DATA_PACKAGE_KINDS
    MEMBERSHIP_TOKEN_FILE_NAME = MEMBERSHIP_TOKEN_FILE_NAME


class PathNamespace:
    """路径操作命名空间"""

    @staticmethod
    def get_project_root() -> Path:
        """获取项目根目录"""
        from .path_manager import PathManager
        return PathManager.get_project_root()

    @staticmethod
    def get_venv_python() -> Path:
        """项目 ``venv`` 解释器路径（文件未必存在）。"""
        from .path_manager import PathManager
        return PathManager.get_venv_python()

    @staticmethod
    def get_sys_python() -> Path:
        """系统解释器（venv 外）。"""
        from .path_manager import PathManager
        return PathManager.get_sys_python()

    @staticmethod
    def get_python(*, allow_sys_fallback: bool = True) -> Path:
        """可执行解释器：优先 venv；可选回退系统解释器。"""
        from .path_manager import PathManager
        return PathManager.get_python(allow_sys_fallback=allow_sys_fallback)

    @staticmethod
    def get_core_root() -> Path:
        """获取 core 目录"""
        from .path_manager import PathManager
        return PathManager.get_core_root()

    @staticmethod
    def get_userspace_root() -> Path:
        """获取 userspace 目录"""
        from .path_manager import PathManager
        return PathManager.get_userspace_root()

    @staticmethod
    def bind_userspace_package(root: Optional[Union[str, Path]] = None) -> Path:
        """确保 ``import userspace…`` 指向当前（或指定）userspace 根。"""
        from .path_manager import PathManager
        target = None if root is None else Path(root)
        return PathManager.bind_userspace_package(target)

    @staticmethod
    def resolve_userspace_target(raw: Optional[Union[str, Path]] = None) -> Path:
        """安装 / precheck：规范化并校验可写性"""
        from .path_manager import PathManager
        return PathManager.resolve_userspace_target(raw)

    @staticmethod
    def get_system_root() -> Path:
        """获取 system 目录"""
        from .path_manager import PathManager
        return PathManager.get_system_root()

    @staticmethod
    def get_membership_directory() -> Path:
        """会员配置与凭证目录：userspace/system/config/membership/"""
        from .path_manager import PathManager
        return PathManager.get_membership_directory()

    @staticmethod
    def get_membership_config_path() -> Path:
        """官网地址等会员配置：userspace/system/config/membership/membership.json"""
        from .path_manager import PathManager
        return PathManager.get_membership_config_path()

    @staticmethod
    def get_membership_token_file() -> Path:
        """官网通用凭证文件"""
        from .path_manager import PathManager
        return PathManager.get_membership_token_file()

    @staticmethod
    def get_default_config_root() -> Path:
        """获取默认配置目录"""
        from .path_manager import PathManager
        return PathManager.get_default_config_root()

    @staticmethod
    def get_user_config_root() -> Path:
        """获取用户配置目录"""
        from .path_manager import PathManager
        return PathManager.get_user_config_root()

    @staticmethod
    def get_user_prefs_root() -> Path:
        """获取用户偏好目录（同意 / 反馈开关 / UI helper 等，非 default_config 合并项）"""
        from .path_manager import PathManager
        return PathManager.get_user_prefs_root()

    @staticmethod
    def get_data_config_path() -> Path:
        """用户数据配置：userspace/system/config/data/data.json"""
        from .path_manager import PathManager
        return PathManager.get_data_config_path()

    @staticmethod
    def get_worker_config_path() -> Path:
        """用户调度配置：userspace/system/config/worker/worker.json"""
        from .path_manager import PathManager
        return PathManager.get_worker_config_path()

    @staticmethod
    def get_system_db_directory() -> Path:
        """获取系统数据库目录"""
        from .path_manager import PathManager
        return PathManager.get_system_db_directory()

    @staticmethod
    def get_backup_directory() -> Path:
        """获取备份目录"""
        from .path_manager import PathManager
        return PathManager.get_backup_directory()

    @staticmethod
    def get_backup_data_directory() -> Path:
        """获取备份数据目录：userspace/system/db/backup/data/"""
        from .path_manager import PathManager
        return PathManager.get_backup_data_directory()

    @staticmethod
    def get_updater_directory() -> Path:
        """获取 updater 目录"""
        from .path_manager import PathManager
        return PathManager.get_updater_directory()

    @staticmethod
    def get_userspace_tmp_directory() -> Path:
        """获取临时目录"""
        from .path_manager import PathManager
        return PathManager.get_userspace_tmp_directory()

    @staticmethod
    def get_packages_root() -> Path:
        """静态数据包根目录：userspace/system/.ntq/packages/"""
        from .path_manager import PathManager
        return PathManager.get_packages_root()

    @staticmethod
    def get_data_package_directory(kind: str = "demo") -> Path:
        """按类型返回数据包目录：packages/{demo|member|full}/"""
        from .path_manager import PathManager
        return PathManager.get_data_package_directory(kind)

    @staticmethod
    def get_install_demo_package_directory() -> Path:
        """演示安装包目录（packages/demo/；导出 / 下载共用）"""
        from .path_manager import PathManager
        return PathManager.get_install_demo_package_directory()

    @staticmethod
    def get_strategies_root() -> Path:
        """获取策略根目录"""
        from .path_manager import PathManager
        return PathManager.get_strategies_root()

    @staticmethod
    def get_extension_root() -> Path:
        """core 直接消费的扩展根：userspace/extension/"""
        from .path_manager import PathManager
        return PathManager.get_extension_root()

    @staticmethod
    def get_modules_root() -> Path:
        """自定义模块根：userspace/modules/"""
        from .path_manager import PathManager
        return PathManager.get_modules_root()

    @staticmethod
    def get_module_enabled_path() -> Path:
        """模块开关状态：userspace/modules/module_enabled.yaml"""
        from .path_manager import PathManager
        return PathManager.get_module_enabled_path()

    @staticmethod
    def get_tags_root() -> Path:
        """获取 Tag 根目录"""
        from .path_manager import PathManager
        return PathManager.get_tags_root()

    @staticmethod
    def get_series_relation_root() -> Path:
        """序列关系写根：userspace/extension/series_relation/"""
        from .path_manager import PathManager
        return PathManager.get_series_relation_root()

    @staticmethod
    def get_series_relation_directory(key_or_rel: str) -> Path:
        """指定序列关系场景目录。"""
        from .path_manager import PathManager
        return PathManager.get_series_relation_directory(key_or_rel)

    @staticmethod
    def get_series_relation_settings_path(key_or_rel: str) -> Path:
        """场景 settings.py。"""
        from .path_manager import PathManager
        return PathManager.get_series_relation_settings_path(key_or_rel)

    @staticmethod
    def get_series_relation_results_directory(key_or_rel: str) -> Path:
        """场景 results/ 目录。"""
        from .path_manager import PathManager
        return PathManager.get_series_relation_results_directory(key_or_rel)

    @staticmethod
    def get_data_source_root() -> Path:
        """官网续传数据源根 ntq_external（发现仍走内容根聚合）。"""
        from .path_manager import PathManager
        return PathManager.get_data_source_root()

    # ========== 策略和Tag路径（额外方法）==========

    @staticmethod
    def get_strategy_directory(strategy_name: str) -> Path:
        """获取指定策略的目录"""
        from .path_manager import PathManager
        return PathManager.get_strategy_directory(strategy_name)

    @staticmethod
    def coerce_strategy_folder(strategy_folder_or_rel: Union[str, Path]) -> Path:
        """Normalize strategy root: absolute discovered folder or userspace/strategies/{rel}."""
        from .path_manager import PathManager
        return PathManager.coerce_strategy_folder(strategy_folder_or_rel)

    @staticmethod
    def get_tag_directory(tag_name: str) -> Path:
        """获取指定 Tag scenario 的目录（``userspace/extension/tags/{name}/``）。"""
        from .path_manager import PathManager
        return PathManager.get_tag_scenario_directory(tag_name)

    @staticmethod
    def get_strategy_simulations_directory(strategy_name: str) -> Path:
        """获取策略仿真版本根目录（``results/simulations/``）。"""
        from .path_manager import PathManager
        return PathManager.get_strategy_simulations_directory(strategy_name)

    @staticmethod
    def get_strategy_simulation_step_directory(
        strategy_name: str,
        version_id: Union[str, int],
        step: str,
    ) -> Path:
        """获取单步仿真产物目录（``simulations/{version_id}/{step}/``）。"""
        from .path_manager import PathManager
        return PathManager.get_strategy_simulation_step_directory(
            strategy_name, version_id, step
        )

    @staticmethod
    def get_strategy_scan_results_directory(strategy_name: str) -> Path:
        """获取策略扫描结果目录"""
        from .path_manager import PathManager
        return PathManager.get_strategy_scan_results_directory(strategy_name)

    @staticmethod
    def get_strategy_attribution_directory(strategy_name: str) -> Path:
        """战役产物根目录（``results/attribution/``）。"""
        from .path_manager import PathManager
        return PathManager.get_strategy_attribution_directory(strategy_name)

    # ========== 扩展路径 API ==========

    @staticmethod
    def is_safe_extension_id(name: str) -> bool:
        """userspace 扩展目录/文件名是否安全。"""
        from .path_manager import PathManager
        return PathManager.is_safe_extension_id(name)

    @staticmethod
    def get_templates_root() -> Path:
        """脚手架模板根：userspace/system/templates/"""
        from .path_manager import PathManager
        return PathManager.get_templates_root()

    @staticmethod
    def get_table_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_table_scaffold_template()

    @staticmethod
    def get_data_contract_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_data_contract_scaffold_template()

    @staticmethod
    def get_adapter_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_adapter_scaffold_template()

    @staticmethod
    def get_post_processor_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_post_processor_scaffold_template()

    @staticmethod
    def get_data_source_handler_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_data_source_handler_scaffold_template()

    @staticmethod
    def get_series_relation_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_series_relation_scaffold_template()

    @staticmethod
    def get_strategy_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_strategy_scaffold_template()

    @staticmethod
    def get_tag_scaffold_template() -> Path:
        from .path_manager import PathManager
        return PathManager.get_tag_scaffold_template()

    @staticmethod
    def get_llm_providers_directory() -> Path:
        """大模型供应商：userspace/system/config/llm_providers/"""
        from .path_manager import PathManager
        return PathManager.get_llm_providers_directory()

    @staticmethod
    def get_llm_provider_directory(provider_id: str) -> Path:
        from .path_manager import PathManager
        return PathManager.get_llm_provider_directory(provider_id)

    @staticmethod
    def get_agent_extensions_directory() -> Path:
        """Agent 本机覆盖：userspace/extension/agent/"""
        from .path_manager import PathManager
        return PathManager.get_agent_extensions_directory()

    @staticmethod
    def get_agent_tools_directory() -> Path:
        from .path_manager import PathManager
        return PathManager.get_agent_tools_directory()

    @staticmethod
    def get_agent_templates_directory() -> Path:
        from .path_manager import PathManager
        return PathManager.get_agent_templates_directory()

    @staticmethod
    def get_agent_prompts_directory() -> Path:
        from .path_manager import PathManager
        return PathManager.get_agent_prompts_directory()

    @staticmethod
    def get_data_source_handler_directory(handler_name: str) -> Path:
        """获取数据源处理器目录"""
        from .path_manager import PathManager
        return PathManager.get_data_source_handler_directory(handler_name)

    @staticmethod
    def get_data_source_handlers_directory() -> Path:
        """获取数据源处理器根目录"""
        from .path_manager import PathManager
        return PathManager.get_data_source_handlers_directory()

    @staticmethod
    def get_data_source_providers_directory() -> Path:
        """获取数据源 providers 根目录"""
        from .path_manager import PathManager
        return PathManager.get_data_source_providers_directory()

    @staticmethod
    def get_data_source_provider_directory(provider_name: str) -> Path:
        """获取指定数据源 provider 的目录"""
        from .path_manager import PathManager
        return PathManager.get_data_source_provider_directory(provider_name)

    @staticmethod
    def get_data_source_mapping_path() -> Path:
        """获取数据源映射路径"""
        from .path_manager import PathManager
        return PathManager.get_data_source_mapping_path()

    @staticmethod
    def get_userspace_ntq_directory() -> Path:
        """获取 userspace NTQ 目录：userspace/system/.ntq/"""
        from .path_manager import PathManager
        return PathManager.get_userspace_ntq_directory()

    @staticmethod
    def get_run_status_directory() -> Path:
        """renew 任务栏状态：userspace/system/.ntq/run_status/"""
        from .path_manager import PathManager
        return PathManager.get_run_status_directory()

    @staticmethod
    def get_agent_lab_directory() -> Path:
        """助理 lab 运行记录：userspace/system/.ntq/agent/lab/"""
        from .path_manager import PathManager
        return PathManager.get_agent_lab_directory()

    # ========== 策略路径扩展 API ==========

    @staticmethod
    def get_strategy_settings_path(strategy_name: str) -> Path:
        """获取策略配置文件路径"""
        from .path_manager import PathManager
        return PathManager.get_strategy_settings_path(strategy_name)

    @staticmethod
    def get_strategy_results_directory(strategy_name: str) -> Path:
        """获取策略结果目录"""
        from .path_manager import PathManager
        return PathManager.get_strategy_results_directory(strategy_name)

    @staticmethod
    def get_tag_scenario_settings_path(scenario_name: str) -> Path:
        """获取 Tag scenario 配置文件路径"""
        from .path_manager import PathManager
        return PathManager.get_tag_scenario_settings_path(scenario_name)

    @staticmethod
    def get_tag_scenario_worker_path(scenario_name: str) -> Path:
        """获取 Tag scenario worker 文件路径"""
        from .path_manager import PathManager
        return PathManager.get_tag_scenario_worker_path(scenario_name)

class MetaNamespace:
    """元数据操作命名空间"""

    @staticmethod
    def core_version() -> Optional[str]:
        """获取 core 版本号"""
        core_info = MetaNamespace.core_info()
        if core_info is None:
            return None
        v = core_info.get("version")
        return str(v) if v is not None else None

    @staticmethod
    def core_info() -> Optional[Dict[str, Any]]:
        """读取 ``core/system.json``（与 ``core.system`` 同源；不 import 该模块）。"""
        from .path_manager import PathManager

        meta_file = PathManager.get_core_root() / "system.json"
        if not meta_file.is_file():
            return None
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None


class CacheNamespace:
    """缓存管理命名空间"""

    @staticmethod
    def clear_userspace_cache() -> None:
        """清理 userspace 路径缓存"""
        from .path_manager import PathManager
        PathManager.clear_userspace_cache()


class ConfigNamespace:
    """配置管理命名空间"""

    @staticmethod
    def get_assumed_latest_completed_trading_date() -> Optional[str]:
        """扫描/回测假定最新已完成交易日；不裁 renew 截止。见 docs/DATA_JSON.md。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_assumed_latest_completed_trading_date()

    @staticmethod
    def get_default_start_date() -> str:
        """全局历史地板（空表 renew、回测默认 start 等）。见 docs/DATA_JSON.md。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_default_start_date()

    @staticmethod
    def get_default_market_id() -> str:
        """
        ``data.json`` → ``default_market_id``（全系统默认市场 id）。
        """
        from .config_manager import ConfigManager
        return ConfigManager.get_default_market_id()

    @staticmethod
    def get_use_sample_stock_list() -> Optional[int]:
        """
        开发样本股票池规模（``core/modules/data_manager/core/dev/sample_stock_list/stratified_N.csv``）。

        - 正整数 ``N`` → 使用 ``stratified_N.csv``
        - 未配置 / 空 / 非正数 → 全市场
        """
        from .config_manager import ConfigManager
        return ConfigManager.get_use_sample_stock_list()

    @staticmethod
    def load_database_config(database_type: str | None = None) -> Dict[str, Any]:
        """
        加载数据库配置（自动合并 userspace 配置）

        加载流程：
        1. 加载 core/default_config/database/common.json（公用配置，包含 database_type）
        2. 加载 core/default_config/database/{database_type}.json（数据库专用配置）
        3. 合并：database_type 配置覆盖 common 配置
        4. 加载 userspace/system/config/database/common.json（用户公用配置，如果存在）
        5. 加载 userspace/system/config/database/{database_type}.json（用户数据库配置，如果存在）
        6. 深度合并：用户配置覆盖默认配置
        7. 环境变量覆盖（最高优先级）

        Args:
            database_type: 数据库类型（'postgresql', 'mysql'）
                          如果为 None，从配置文件中获取

        Returns:
            合并后的数据库配置字典，格式：
            {
                'database_type': 'postgresql',
                'postgresql': {...},  # 或 'mysql': {...}
                'batch_write': {...}
            }
        """
        from .config_manager import ConfigManager
        return ConfigManager.load_database_config(database_type)

    @staticmethod
    def load_core_config(
        config_name: str,
        deep_merge_fields: Set[str] | None = None,
        override_fields: Set[str] | None = None
    ) -> Dict[str, Any]:
        """
        加载核心配置（自动合并 userspace 配置）

        加载流程：
        1. 加载 core/default_config/{config_name}.json（默认配置）
        2. 加载 userspace/system/config 下对应覆盖文件（如果存在）
        3. 深度合并：用户配置覆盖默认配置

        Args:
            config_name: 配置文件名（不含 .json 后缀）
            deep_merge_fields: 需要深度合并的字段名集合
            override_fields: 需要完全覆盖的字段名集合

        Returns:
            合并后的配置字典
        """
        from .config_manager import ConfigManager
        return ConfigManager.load_core_config(
            config_name,
            deep_merge_fields=deep_merge_fields,
            override_fields=override_fields
        )

    @staticmethod
    def load_data_config() -> Dict[str, Any]:
        """
        加载数据配置（合并后的完整配置）

        Returns:
            数据配置字典，包含 default_start_date, decimal_places 等
        """
        from .config_manager import ConfigManager
        return ConfigManager.load_data_config()

    @staticmethod
    def load_benchmark_stock_index_list() -> List[Dict[str, Any]]:
        """
        获取全局基准股票指数列表（benchmark_stock_index_list）。

        - 默认值来自 core/default_config/data.json；
        - 用户可以在 userspace/system/config/data/data.json 中覆盖或扩展该列表，
          合并逻辑由 ConfigManager.load_core_config 负责。

        Returns:
            基准股票指数列表，包含 id, name, description, type 等字段
        """
        from .config_manager import ConfigManager
        return ConfigManager.load_benchmark_stock_index_list()

    @staticmethod
    def get_decimal_places() -> int:
        """``data.json`` → ``decimal_places.default``（默认 2）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_decimal_places()

    @staticmethod
    def get_adj_factor_event_decimal_places() -> Dict[str, int]:
        """``data.json`` → ``decimal_places.adj_factor_event`` 精度块。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_adj_factor_event_decimal_places()

    @staticmethod
    def get_database_type() -> str:
        """当前数据库类型（``postgresql`` / ``mysql`` 等）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_database_type()

    @staticmethod
    def get_simulation_results_max_stale_envs() -> int:
        """``data.json`` → ``retention.simulation_results_max_stale_envs``（默认 5）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_simulation_results_max_stale_envs()

    @staticmethod
    def get_workbench_db_max_versions() -> int:
        """``data.json`` → ``retention.workbench_db_max_versions``（默认 50）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_workbench_db_max_versions()

    @staticmethod
    def get_scan_results_max_versions() -> int:
        """``data.json`` → ``retention.scan_results_max_versions``（默认 10）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_scan_results_max_versions()

    @staticmethod
    def load_ui_config() -> Dict[str, Any]:
        """合并后的 ``ui.json``（dev_port / bff_port）。"""
        from .config_manager import ConfigManager
        return ConfigManager.load_ui_config()

    @staticmethod
    def get_ui_dev_port() -> int:
        """``ui.json`` → ``dev_port``（CRA 开发前端）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_ui_dev_port()

    @staticmethod
    def get_ui_bff_port() -> int:
        """``ui.json`` → ``bff_port``（Flask BFF / 生产入口）。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_ui_bff_port()

    @staticmethod
    def get_ui_listen_ports() -> tuple:
        """``(dev_port, bff_port)``。"""
        from .config_manager import ConfigManager
        return ConfigManager.get_ui_listen_ports()

    @staticmethod
    def merge_market_rules_dicts(
        core: Dict[str, Any],
        user: Dict[str, Any],
    ) -> Dict[str, Any]:
        """合并市场规则配置（供 discovery.load_overridable_config 的 merge_fn）。"""
        from .config_merge_policies import ConfigMergePolicies
        return ConfigMergePolicies.merge_market_rules_dicts(core, user)


class DiscoveryNamespace:
    """配置发现命名空间"""

    @staticmethod
    def discover_configs(domain: str = "", *, pattern: str = "*.json") -> List[str]:
        """
        扫描 core / userspace 下指定 domain 的 JSON 配置 id（无后缀），并集排序。

        Args:
            domain: 配置域（如 "markets", "data_source" 等）
            pattern: 文件匹配模式（默认 "*.json"）

        Returns:
            配置 ID 列表（排序后）
        """
        from .discovery_manager import DiscoveryManager
        return DiscoveryManager.discover_configs(domain, pattern=pattern)

    @staticmethod
    def load_overridable_config(
        domain: str,
        config_id: str,
        *,
        merge_fn: Optional[Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = None,
        deep_merge_fields: Optional[Set[str]] = None,
        override_fields: Optional[Set[str]] = None,
        file_type: str = "json",
    ) -> Dict[str, Any]:
        """
        加载可覆盖配置。

        Args:
            domain: 配置域（如 "markets", "data_source" 等）
            config_id: 配置 ID（如 "china_a_stock"）
            merge_fn: 自定义合并函数（可选）
            deep_merge_fields: 需要深度合并的字段名集合（可选）
            override_fields: 需要完全覆盖的字段名集合（可选）
            file_type: 文件类型（默认 "json"）

        Returns:
            合并后的配置字典

        Raises:
            OverridableConfigNotFoundError: 当 core 和 userspace 均未找到有效配置时
        """
        from .discovery_manager import DiscoveryManager
        return DiscoveryManager.load_overridable_config(
            domain,
            config_id,
            merge_fn=merge_fn,
            deep_merge_fields=deep_merge_fields,
            override_fields=override_fields,
            file_type=file_type,
        )