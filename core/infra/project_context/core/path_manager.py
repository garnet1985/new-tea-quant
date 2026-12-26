"""Path Manager - 路径管理器"""
from pathlib import Path
from typing import Optional, Union
import importlib.util
import logging
import os
import sys
import types

from core.infra.project_context.constants import (
    ENV_NEW_TEA_QUANT_USERSPACE_ROOT,
    ENV_NTQ_USERSPACE_ROOT,
    PROJECT_ROOT_MARKERS,
)
from core.infra.project_context.contracts import (
    DATA_PACKAGE_KINDS,
    MEMBERSHIP_TOKEN_FILE_NAME,
)

logger = logging.getLogger(__name__)


class PathManager:
    """路径管理器 - 提供项目常用路径的快捷访问"""

    _root_cache: Optional[Path] = None
    _userspace_cache: Optional[Path] = None
    _bound_userspace_root: Optional[Path] = None

    @staticmethod
    def clear_userspace_cache() -> None:
        """清理 userspace 路径缓存（当路径变化后强制重新计算）"""
        PathManager._drop_userspace_modules()
        PathManager._userspace_cache = None
        PathManager._bound_userspace_root = None

    @staticmethod
    def _drop_userspace_modules() -> None:
        """丢掉已缓存的 ``userspace.*``，避免外置路径切换后仍指向旧包。"""
        for key in list(sys.modules):
            if key == "userspace" or key.startswith("userspace."):
                del sys.modules[key]

    @staticmethod
    def bind_userspace_package(root: Optional[Path] = None) -> Path:
        """
        让 ``import userspace…`` 解析到当前 userspace 根。

        仓库根常在 ``sys.path`` 上，默认会优先吃到 ``<repo>/userspace``；
        外置 userspace 时必须把包 ``__path__`` 绑到实际根，否则扩展/适配器导入失败。

        若 ``userspace`` 已在 ``sys.modules`` 且 ``__path__`` 已指向 target
        （例如 ``clear_userspace_cache`` 后、子模块 import 途中又触发 bind），
        只恢复 ``_bound_userspace_root``，**不得** ``_drop_userspace_modules``，
        否则会删掉正在加载的父包并触发 ``KeyError``。
        """
        target = (root or PathManager.get_userspace_root()).resolve()
        existing = sys.modules.get("userspace")
        paths = list(getattr(existing, "__path__", []) or []) if existing else []
        already_on_target = bool(paths) and Path(paths[0]).resolve() == target
        if already_on_target:
            PathManager._bound_userspace_root = target
            return target

        PathManager._drop_userspace_modules()
        root_s = str(target)
        init_py = target / "__init__.py"
        if init_py.is_file():
            spec = importlib.util.spec_from_file_location(
                "userspace",
                init_py,
                submodule_search_locations=[root_s],
            )
            if spec is not None and spec.loader is not None:
                mod = importlib.util.module_from_spec(spec)
                mod.__path__ = [root_s]  # type: ignore[attr-defined]
                sys.modules["userspace"] = mod
                spec.loader.exec_module(mod)
                PathManager._bound_userspace_root = target
                return target

        mod = types.ModuleType("userspace")
        mod.__file__ = root_s
        mod.__path__ = [root_s]  # type: ignore[attr-defined]
        mod.__package__ = "userspace"
        sys.modules["userspace"] = mod
        PathManager._bound_userspace_root = target
        return target

    @staticmethod
    def get_project_root() -> Path:
        """获取项目根目录的绝对路径（通过.git、pyproject.toml等标记定位）"""
        if PathManager._root_cache is not None:
            return PathManager._root_cache

        current_file = Path(__file__).resolve()
        current_dir = current_file.parent

        for parent in [current_dir] + list(current_dir.parents):
            for marker in PROJECT_ROOT_MARKERS:
                if (parent / marker).exists():
                    PathManager._root_cache = parent
                    return parent

        fallback_root = current_dir.parent.parent.parent.parent.parent
        PathManager._root_cache = fallback_root
        return fallback_root

    @staticmethod
    def get_venv_python() -> Path:
        """项目 ``venv`` 解释器路径（文件未必存在；不 ``resolve()``）。"""
        root = PathManager.get_project_root()
        if os.name == "nt":
            return root / "venv" / "Scripts" / "python.exe"
        return root / "venv" / "bin" / "python"

    @staticmethod
    def get_sys_python() -> Path:
        """系统解释器（venv 外的 base interpreter；不在 venv 内时即当前进程）。"""
        base_exe = getattr(sys, "_base_executable", "") or ""
        if base_exe:
            p = Path(base_exe)
            if p.is_file():
                return p
        prefix = Path(sys.base_prefix)
        if os.name == "nt":
            candidates = (prefix / "python.exe", prefix / "Scripts" / "python.exe")
        else:
            candidates = (prefix / "bin" / "python3", prefix / "bin" / "python")
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return Path(sys.executable)

    @staticmethod
    def get_python(*, allow_sys_fallback: bool = True) -> Path:
        """可执行解释器：优先 ``venv``；没有则按 ``allow_sys_fallback`` 回退系统解释器。"""
        vpy = PathManager.get_venv_python()
        if vpy.is_file():
            return vpy
        if allow_sys_fallback:
            return PathManager.get_sys_python()
        raise FileNotFoundError(f"venv python not found: {vpy}")

    @staticmethod
    def get_core_root() -> Path:
        """获取 core 目录的绝对路径"""
        return PathManager.get_project_root() / "core"

    @staticmethod
    def _userspace_state_file() -> Path:
        return PathManager.get_project_root() / ".ntq" / "userspace-path.json"

    @staticmethod
    def _read_userspace_path_from_state() -> Optional[Path]:
        """读 ``.ntq/userspace-path.json``；坏文件或空路径返回 None。"""
        state_file = PathManager._userspace_state_file()
        if not state_file.is_file():
            return None
        try:
            import json

            payload = json.loads(state_file.read_text(encoding="utf-8"))
            state_path = str(payload.get("userspacePath", "")).strip()
            if not state_path:
                return None
            return Path(state_path).expanduser().resolve()
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return None

    @staticmethod
    def _assert_userspace_target_writable(target: Path) -> None:
        """安装 / precheck：目标须为目录（或尚不存在），且最近已存在祖先可写。"""
        if target.exists() and not target.is_dir():
            raise ValueError(f"userspace 路径已存在但不是目录: {target}")

        probe = target if target.exists() else target.parent
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        if not probe.exists():
            raise ValueError(f"无法解析 userspace 路径的父目录: {target}")
        if not os.access(probe, os.W_OK | os.X_OK):
            raise PermissionError(f"userspace 路径非法或无权限（不可写）: {target}")

        import tempfile

        try:
            fd, name = tempfile.mkstemp(prefix=".ntq_us_probe_", dir=str(probe))
            os.close(fd)
            os.unlink(name)
        except OSError as exc:
            raise PermissionError(
                f"userspace 路径非法或无权限（不可写）: {target}"
            ) from exc

    @staticmethod
    def get_userspace_root() -> Path:
        """
        获取 userspace 目录的绝对路径（运行时 SOT）。

        优先级：
            1. 环境变量 NEW_TEA_QUANT_USERSPACE_ROOT（最高优先级）
            2. 环境变量 NTQ_USERSPACE_ROOT
            3. 配置文件 .ntq/userspace-path.json
            4. 项目根目录/userspace（默认）

        已配置路径即使目录尚不存在也直接返回，禁止静默回落到项目内 userspace。
        """
        if PathManager._userspace_cache is not None:
            PathManager.bind_userspace_package(PathManager._userspace_cache)
            return PathManager._userspace_cache

        for env_path in (
            os.getenv(ENV_NEW_TEA_QUANT_USERSPACE_ROOT),
            os.getenv(ENV_NTQ_USERSPACE_ROOT),
        ):
            text = (env_path or "").strip()
            if text:
                p = Path(text).expanduser().resolve()
                PathManager._userspace_cache = p
                PathManager.bind_userspace_package(p)
                return p

        from_state = PathManager._read_userspace_path_from_state()
        if from_state is not None:
            PathManager._userspace_cache = from_state
            PathManager.bind_userspace_package(from_state)
            return from_state

        new_path = (PathManager.get_project_root() / "userspace").resolve()
        PathManager._userspace_cache = new_path
        PathManager.bind_userspace_package(new_path)
        return new_path

    @staticmethod
    def resolve_userspace_target(raw: Optional[Union[str, Path]] = None) -> Path:
        """
        安装 / BFF precheck 专用：规范化并校验可写性，失败抛错。

        - ``raw`` 有内容：``expanduser().resolve()`` 后做可写性检查。
        - ``raw`` 为空：沿用已有 json 指针，否则默认 ``<repo>/userspace``，再校验。
        """
        text = "" if raw is None else str(raw).strip()
        if text:
            target = Path(text).expanduser().resolve()
        else:
            from_state = PathManager._read_userspace_path_from_state()
            if from_state is not None:
                target = from_state
            else:
                target = (PathManager.get_project_root() / "userspace").resolve()

        PathManager._assert_userspace_target_writable(target)
        return target

    @staticmethod
    def get_strategies_root() -> Path:
        """获取策略根目录：userspace/strategies/"""
        return PathManager.get_userspace_root() / "strategies"

    @staticmethod
    def get_extension_root() -> Path:
        """core 直接消费的扩展根：userspace/extension/"""
        return PathManager.get_userspace_root() / "extension"

    @staticmethod
    def get_modules_root() -> Path:
        """自定义模块根：userspace/modules/"""
        return PathManager.get_userspace_root() / "modules"

    @staticmethod
    def get_module_enabled_path() -> Path:
        """模块开关状态：userspace/modules/module_enabled.yaml"""
        return PathManager.get_modules_root() / "module_enabled.yaml"

    @staticmethod
    def is_safe_extension_id(name: str) -> bool:
        """userspace 目录/文件名：无路径段、非隐藏（历史名；用于 module / provider id 等）。"""
        text = str(name or "").strip()
        if not text or text in {".", ".."}:
            return False
        if "/" in text or "\\" in text:
            return False
        return not text.startswith(".")

    @staticmethod
    def get_system_root() -> Path:
        """获取系统根目录：userspace/system/"""
        return PathManager.get_userspace_root() / "system"

    @staticmethod
    def get_membership_directory() -> Path:
        """会员配置与凭证目录：userspace/system/config/membership/"""
        return PathManager.get_user_config_root() / "membership"

    @staticmethod
    def get_membership_config_path() -> Path:
        """官网地址等会员配置：userspace/system/config/membership/membership.json"""
        return PathManager.get_membership_directory() / "membership.json"

    @staticmethod
    def get_membership_token_file() -> Path:
        """官网通用凭证：userspace/system/config/membership/{MEMBERSHIP_TOKEN_FILE_NAME}"""
        return PathManager.get_membership_directory() / MEMBERSHIP_TOKEN_FILE_NAME

    @staticmethod
    def get_default_config_root() -> Path:
        """获取默认配置目录：core/default_config/"""
        return PathManager.get_project_root() / "core" / "default_config"

    @staticmethod
    def get_user_config_root() -> Path:
        """获取用户配置目录：userspace/system/config/（与 default_config 深度合并）"""
        return PathManager.get_system_root() / "config"

    @staticmethod
    def get_user_prefs_root() -> Path:
        """
        用户偏好 / 一次性状态：userspace/system/config/prefs/

        不做 default_config 合并；也不放 ``.ntq/``
        （``devcli.py cgc`` 会清掉缓存，同意/关闭账本等应保留）。
        """
        return PathManager.get_user_config_root() / "prefs"

    @staticmethod
    def get_data_config_path() -> Path:
        """用户数据配置：userspace/system/config/data/data.json"""
        return PathManager.get_user_config_root() / "data" / "data.json"

    @staticmethod
    def get_worker_config_path() -> Path:
        """用户调度配置：userspace/system/config/worker/worker.json"""
        return PathManager.get_user_config_root() / "worker" / "worker.json"

    # ========== 系统目录 ==========

    @staticmethod
    def get_system_db_directory() -> Path:
        """获取系统数据库目录：userspace/system/db/"""
        return PathManager.get_system_root() / "db"

    @staticmethod
    def get_backup_directory() -> Path:
        """获取备份目录：userspace/system/db/backup/"""
        return PathManager.get_system_db_directory() / "backup"

    @staticmethod
    def get_backup_data_directory() -> Path:
        """获取备份数据目录：userspace/system/db/backup/data/"""
        return PathManager.get_backup_directory() / "data"

    @staticmethod
    def get_updater_directory() -> Path:
        """获取应用升级器目录：userspace/system/updater/"""
        return PathManager.get_system_root() / "updater"

    @staticmethod
    def get_userspace_ntq_directory() -> Path:
        """获取 NTQ 内部目录：userspace/system/.ntq/"""
        return PathManager.get_system_root() / ".ntq"

    @staticmethod
    def get_run_status_directory() -> Path:
        """renew 任务栏状态：userspace/system/.ntq/run_status/"""
        return PathManager.get_userspace_ntq_directory() / "run_status"

    @staticmethod
    def get_agent_lab_directory() -> Path:
        """助理 lab 运行记录：userspace/system/.ntq/agent/lab/"""
        return PathManager.get_userspace_ntq_directory() / "agent" / "lab"

    @staticmethod
    def get_userspace_tmp_directory() -> Path:
        """获取临时目录：userspace/system/.ntq/tmp/"""
        return PathManager.get_userspace_ntq_directory() / "tmp"

    @staticmethod
    def get_packages_root() -> Path:
        """静态数据包根目录：userspace/system/.ntq/packages/"""
        return PathManager.get_userspace_ntq_directory() / "packages"

    @staticmethod
    def get_data_package_directory(kind: str = "demo") -> Path:
        """按类型返回数据包目录：userspace/system/.ntq/packages/{demo|member|full}/。"""
        key = str(kind or "demo").strip().lower() or "demo"
        if key not in DATA_PACKAGE_KINDS:
            raise ValueError(
                f"未知数据包类型: {kind!r}（可选: {', '.join(DATA_PACKAGE_KINDS)}）"
            )
        return PathManager.get_packages_root() / key

    @staticmethod
    def get_install_demo_package_directory() -> Path:
        """演示安装包目录（packages/demo/；导出与下载共用）。"""
        return PathManager.get_data_package_directory("demo")

    # ========== 策略相关路径 ==========

    @staticmethod
    def coerce_strategy_folder(strategy_folder_or_rel: Union[str, Path]) -> Path:
        """Normalize a strategy root.

        - Absolute path → discovered strategy folder (preferred after discovery).
        - Relative name/path → ``userspace/strategies/{rel}`` (bootstrap / API id only).
        """
        if strategy_folder_or_rel is None:
            raise ValueError("strategy folder/path 不能为空")
        p = Path(strategy_folder_or_rel)
        if p.is_absolute():
            return p
        rel = str(strategy_folder_or_rel).strip().replace("\\", "/").lstrip("/")
        if not rel:
            raise ValueError("strategy folder/path 不能为空")
        return PathManager.get_strategies_root() / rel

    @staticmethod
    def get_strategy_directory(strategy_folder_or_rel: Union[str, Path]) -> Path:
        """策略根目录：优先绝对 discovered folder，否则拼到 userspace/strategies/。"""
        return PathManager.coerce_strategy_folder(strategy_folder_or_rel)

    @staticmethod
    def get_strategy_settings_path(strategy_folder_or_rel: Union[str, Path]) -> Path:
        """策略 settings.py：``{strategy_root}/settings.py``。"""
        return PathManager.get_strategy_directory(strategy_folder_or_rel) / "settings.py"

    @staticmethod
    def get_strategy_results_directory(strategy_folder_or_rel: Union[str, Path]) -> Path:
        """策略结果目录：``{strategy_root}/results/``。"""
        return PathManager.get_strategy_directory(strategy_folder_or_rel) / "results"

    @staticmethod
    def get_strategy_simulations_directory(
        strategy_folder_or_rel: Union[str, Path],
    ) -> Path:
        """仿真版本根：``{strategy_root}/results/simulations/``。"""
        return (
            PathManager.get_strategy_results_directory(strategy_folder_or_rel)
            / "simulations"
        )

    @staticmethod
    def get_strategy_simulation_step_directory(
        strategy_folder_or_rel: Union[str, Path],
        version_id: Union[str, int],
        step: str,
    ) -> Path:
        """单步产物目录：``{strategy_root}/results/simulations/{version_id}/{step}/``。"""
        step_key = str(step or "").strip().lower()
        step_dir = step_key if step_key in {"enum", "price", "portfolio"} else None
        if step_dir is None:
            raise ValueError(
                f"unsupported simulation step: {step!r} "
                "(expected enum / price / portfolio)"
            )
        vid = str(version_id or "").strip()
        if not vid:
            raise ValueError("version_id 不能为空")
        return (
            PathManager.get_strategy_simulations_directory(strategy_folder_or_rel)
            / vid
            / step_dir
        )

    @staticmethod
    def get_strategy_scan_results_directory(
        strategy_folder_or_rel: Union[str, Path],
    ) -> Path:
        """扫描结果：``{strategy_root}/results/scan/``。"""
        return PathManager.get_strategy_results_directory(strategy_folder_or_rel) / "scan"

    @staticmethod
    def get_strategy_attribution_directory(
        strategy_folder_or_rel: Union[str, Path],
    ) -> Path:
        """战役产物：``{strategy_root}/results/attribution/``。"""
        return (
            PathManager.get_strategy_results_directory(strategy_folder_or_rel)
            / "attribution"
        )

    # ========== Tag（运算资产，userspace 根）==========

    @staticmethod
    def get_tags_root() -> Path:
        """获取 Tag 根目录：userspace/extension/tags/"""
        return PathManager.get_extension_root() / "tags"

    @staticmethod
    def get_tag_scenario_directory(scenario_name: str) -> Path:
        """获取指定 Tag scenario 的目录：userspace/extension/tags/{scenario_name}/"""
        return PathManager.get_tags_root() / scenario_name

    @staticmethod
    def get_tag_scenario_settings_path(scenario_name: str) -> Path:
        """获取指定 Tag scenario 的配置文件：.../tags/{scenario_name}/settings.py"""
        return PathManager.get_tag_scenario_directory(scenario_name) / "settings.py"

    @staticmethod
    def get_tag_scenario_worker_path(scenario_name: str) -> Path:
        """获取指定 Tag scenario 的 hooks 文件：.../tags/{scenario_name}/tag.py"""
        return PathManager.get_tag_scenario_directory(scenario_name) / "tag.py"

    # ========== SeriesRelation 场景 ==========

    @staticmethod
    def get_series_relation_root() -> Path:
        """场景写根：userspace/extension/series_relation/（发现走内容根聚合）。"""
        return PathManager.get_extension_root() / "series_relation"

    @staticmethod
    def get_series_relation_directory(key_or_rel: str) -> Path:
        """指定场景目录：userspace/extension/series_relation/{key_or_rel}/"""
        return PathManager.get_series_relation_root() / str(key_or_rel or "").strip()

    @staticmethod
    def get_series_relation_settings_path(key_or_rel: str) -> Path:
        """场景 settings.py。"""
        return PathManager.get_series_relation_directory(key_or_rel) / "settings.py"

    @staticmethod
    def get_series_relation_results_directory(key_or_rel: str) -> Path:
        """场景产物目录：.../series_relation/{key_or_rel}/results/"""
        return PathManager.get_series_relation_directory(key_or_rel) / "results"

    # ========== extensions: Data Source ==========

    @staticmethod
    def get_data_source_root() -> Path:
        """官网续传数据源根：core/modules/ntq_external/core/data_source/。"""
        return (
            PathManager.get_project_root()
            / "core"
            / "modules"
            / "ntq_external"
            / "core"
            / "data_source"
        )

    @staticmethod
    def get_data_source_mapping_path() -> Path:
        """获取 Data Source mapping 文件：.../data_source/mapping.py"""
        return PathManager.get_data_source_root() / "mapping.py"

    @staticmethod
    def get_data_source_handlers_directory() -> Path:
        """获取 Data Source handlers 目录：.../data_source/handlers/"""
        return PathManager.get_data_source_root() / "handlers"

    @staticmethod
    def get_data_source_handler_directory(handler_name: str) -> Path:
        """获取指定 Data Source handler 的目录：.../data_source/handlers/{handler_name}/"""
        return PathManager.get_data_source_handlers_directory() / handler_name

    @staticmethod
    def get_data_source_providers_directory() -> Path:
        """获取 Data Source providers 目录：.../data_source/providers/"""
        return PathManager.get_data_source_root() / "providers"

    @staticmethod
    def get_data_source_provider_directory(provider_name: str) -> Path:
        """获取指定 Data Source provider 的目录：.../data_source/providers/{provider_name}/"""
        return PathManager.get_data_source_providers_directory() / provider_name

    # ========== system/templates：脚手架种子（发现不扫这里）==========

    @staticmethod
    def get_templates_root() -> Path:
        """脚手架模板根：userspace/system/templates/"""
        return PathManager.get_system_root() / "templates"

    @staticmethod
    def get_table_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "tables" / "empty_table"

    @staticmethod
    def get_data_contract_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "data_contract" / "contract_example"

    @staticmethod
    def get_adapter_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "post_process" / "empty_adapter"

    @staticmethod
    def get_post_processor_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "post_process" / "empty_post_processor"

    @staticmethod
    def get_data_source_handler_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "data_source" / "empty_handler"

    @staticmethod
    def get_series_relation_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "series_relation" / "empty_relation"

    @staticmethod
    def get_strategy_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "strategies" / "empty_strategy"

    @staticmethod
    def get_tag_scaffold_template() -> Path:
        return PathManager.get_templates_root() / "tags" / "empty_scenario"

    # ========== extensions: 大模型供应商（infra.ai） ==========
    @staticmethod
    def get_llm_providers_directory() -> Path:
        """大模型供应商根：userspace/system/config/llm_providers/"""
        return PathManager.get_user_config_root() / "llm_providers"

    @staticmethod
    def get_llm_provider_directory(provider_id: str) -> Path:
        """指定供应商目录：system/config/llm_providers/{provider_id}/"""
        return PathManager.get_llm_providers_directory() / provider_id

    # ========== extension/agent：本机 Agent 覆盖 ==========

    @staticmethod
    def get_agent_extensions_directory() -> Path:
        """Agent 本机覆盖根：userspace/extension/agent/"""
        return PathManager.get_extension_root() / "agent"

    @staticmethod
    def get_agent_tools_directory() -> Path:
        """Agent 用户工具：userspace/extension/agent/tools/"""
        return PathManager.get_agent_extensions_directory() / "tools"

    @staticmethod
    def get_agent_templates_directory() -> Path:
        """Agent 呈现模版：userspace/extension/agent/templates/"""
        return PathManager.get_agent_extensions_directory() / "templates"

    @staticmethod
    def get_agent_prompts_directory() -> Path:
        """Agent 提示词片段：userspace/extension/agent/prompts/"""
        return PathManager.get_agent_extensions_directory() / "prompts"