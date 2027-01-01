from core.infra.cmd_layout import i

import importlib.util
import importlib
from pathlib import Path
from typing import Any, Dict, List
import logging

from core.modules.data_source.core.base_class.base_handler import BaseHandler
from core.modules.data_source.core.hooks.base import DataSourceHooks
from core.modules.data_source.core.base_class.base_provider import BaseProvider
from core.modules.data_source.core.data_class.config import DataSourceConfig

logger = logging.getLogger(__name__)


class DataSourceManagerHelper:
    """
    DataSource Helper class
    """
    def __init__(self):
        pass

    @staticmethod
    def load_mapping_from_py(mapping_path: Path) -> Dict[str, Any]:
        """
        从 mapping.py 加载 DATA_SOURCES。

        约定：mapping.py 中必须定义 DATA_SOURCES 字典。
        """
        if not mapping_path.exists() or mapping_path.suffix != ".py":
            return None
        try:
            spec = importlib.util.spec_from_file_location("data_source_mapping", mapping_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            data_sources = getattr(mod, "DATA_SOURCES", None)
            if not isinstance(data_sources, dict):
                logger.warning(
                    f"mapping.py 中 DATA_SOURCES 必须是 dict，当前: {type(data_sources)}，路径: {mapping_path}"
                )
                return None
            return data_sources
        except Exception as e:
            logger.warning(f"加载 mapping.py 失败 {mapping_path}: {e}")
            return None

    @staticmethod
    def discover_mappings(mapping_path: Path):
        """发现并加载 mapping.py 中的 DATA_SOURCES。"""
        if not mapping_path.exists():
            logger.error(f"{i('error')} 数据源配置文件不存在: {mapping_path}")
            raise FileNotFoundError(f"data source mapping not found: {mapping_path}")

        if mapping_path.suffix != ".py":
            raise ValueError(
                f"data source mapping 须为 mapping.py，当前: {mapping_path}"
            )
        data_sources = DataSourceManagerHelper.load_mapping_from_py(mapping_path)
        if not data_sources:
            raise ValueError(f"mapping.py 未定义或无效的 DATA_SOURCES，路径: {mapping_path}")

        # 轻度校验：每个 data source 至少要有 handler 字段
        for name, cfg in data_sources.items():
            if not isinstance(cfg, dict):
                logger.error(f"{i('error')} data source '{name}' 的配置必须是对象(dict)，当前类型: {type(cfg)}")
                raise ValueError(f"invalid config for data source '{name}'")
            if "handler" not in cfg:
                logger.error(f"{i('error')} data source '{name}' 缺少必需字段 'handler'")
                raise ValueError(f"data source '{name}' must define 'handler'")

        return data_sources

    @staticmethod
    def load_config_from_py(config_path: Path) -> Dict[str, Any]:
        """
        从 handler 目录的 settings.py 加载配置。

        约定：settings.py 中必须定义 settings 字典，框架原样使用。
        """
        if not config_path.exists() or not config_path.suffix == ".py":
            return None
        try:
            spec = importlib.util.spec_from_file_location("handler_settings", config_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            config = getattr(mod, "settings", None)
            if not isinstance(config, dict):
                logger.warning(f"settings.py 中 settings 必须是 dict，当前: {type(config)}，路径: {config_path}")
                return None
            return {k: v for k, v in config.items() if not (isinstance(k, str) and k.startswith("_"))}
        except Exception as e:
            logger.warning(f"加载 settings.py 失败 {config_path}: {e}")
            return None

    @staticmethod
    def find_handler_class_from_mappings(mapping: Dict[str, Any], name: str) -> Any:
        """
        根据 data_source 名称解析出 Handler 类。

        约定：
        - mapping 中的 handler 字段必须写成：
          - 完整路径: "userspace.extension.data_source.handlers.kline.handler.KlineHandler"
          - 或简写:   "kline.KlineHandler"（落到这份 mapping 所在内容根的 handlers）
        """
        handler_path_raw = mapping.get("handler")
        if not handler_path_raw:
            logger.error(f"Data source {name} 在 mapping 中未配置 handler 路径")
            return None

        content_root = mapping.get("_content_root")
        full_handler_path = DataSourceManagerHelper._normalize_handler_path(
            handler_path_raw, content_root
        )

        try:
            module_path, class_name = full_handler_path.rsplit(".", 1)
        except ValueError:
            logger.error(f"Handler 路径格式不正确: {full_handler_path}")
            return None

        # 从 {name}.handler 模块加载类，无需各 handler 目录下的 __init__.py
        if (
            ".data_source.handlers." in module_path
            and not module_path.endswith(".handler")
        ):
            handler_module_path = module_path + ".handler"
        else:
            handler_module_path = module_path

        try:
            module = importlib.import_module(handler_module_path)
        except ImportError as e:
            logger.error(f"导入 Handler 模块失败 {handler_module_path}: {e}")
            return None

        handler_cls = getattr(module, class_name, None)
        if handler_cls is None:
            logger.error(f"在模块 {handler_module_path} 中未找到 Handler 类 {class_name}")
            return None
        return handler_cls

    @staticmethod
    def _normalize_handler_path(handler_path: str, content_root: Any = None) -> str:
        """
        标准化 handler 路径。

        支持三种形式：
        - 完整路径: "userspace.extension.data_source.handlers….handler.Class"
        - 多级简写: "stock_klines.kline_daily.KlineDailyHandler"（支持嵌套目录）
        - 单级简写: "kline.KlineHandler"

        简写落到 ``content_root`` 这份 mapping 所在的内容根，不默认官网续传包。
        """
        if (
            handler_path.startswith("userspace.modules.")
            or handler_path.startswith("userspace.extension.")
            or handler_path.startswith("core.modules.")
        ):
            return handler_path

        parts = handler_path.split(".")
        if len(parts) < 2:
            logger.error(
                f"Handler 路径格式不正确: {handler_path}，"
                f"期望 'module.ClassName' 或完整 handlers 路径"
            )
            raise ValueError(f"Invalid handler path: {handler_path}")

        class_name = parts[-1]
        module_parts = parts[:-1]
        module_path = ".".join(module_parts)
        if content_root is None or str(content_root).strip() == "":
            raise ValueError(
                f"handler 简写 {handler_path} 缺少内容根，无法定位 handlers"
            )
        from pathlib import Path

        from core.infra.module_manager.core.content_roots import content_import_name

        import_base = content_import_name(Path(str(content_root)))
        if not import_base:
            raise ValueError(f"无法把内容根收成 import 名: {content_root}")
        return f"{import_base}.handlers.{module_path}.{class_name}"

    @staticmethod
    def is_valid_handler(handler_cls: Any) -> bool:
        """
        Check if the handler is valid
        """
        if not handler_cls:
            return False
        if not isinstance(handler_cls, type):
            return False
        if not issubclass(handler_cls, DataSourceHooks) or handler_cls is DataSourceHooks:
            return False
        return True

    @staticmethod
    def create_handler_instance(
        handler_cls: Any,
        data_source_key: str,
        schema: Dict[str, Any],
        config: DataSourceConfig,
        providers: Dict[str, BaseProvider],
        depend_on_data_source_names: List[str] | None = None,
    ) -> Any:
        """
        Create the handler.

        schema: 表 schema 字典（来自 DataManager.get_table(name).load_schema()）。
        """
        if depend_on_data_source_names is None:
            depend_on_data_source_names = []
        try:
            hooks = handler_cls()
            return BaseHandler(
                data_source_key=data_source_key,
                schema=schema,
                config=config,
                providers=providers,
                depend_on_data_source_names=depend_on_data_source_names,
                hooks=hooks,
            )
        except TypeError as e:
            raise ValueError(f"创建 Handler 实例失败: {e}") from e
        