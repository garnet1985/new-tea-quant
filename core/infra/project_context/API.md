# Project Context API 文档

**模块：** `infra.project_context` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。  
> 所列门面入口须有 `__test__/test_api.py` 覆盖。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `ProjectContext`；异常 / 常量 / 合并函数从 [`contracts.py`](./contracts.py) 导入。实现位于 [`core/`](./core/)。

---

## ProjectContext

**描述：** 项目上下文门面（Facade）— `path` / `config` / `meta` / `cache` / `discovery` / `types` 命名空间

### has_base_data

`ProjectContext.has_base_data() -> bool`

- **类型：** `classmethod`
- **状态：** `beta`
- **描述：** 本地是否已有至少一根日 K。没有日 K 时扫描、回测和助手里的策略作业都无法进行。读不到 K 线表时返回 `False`。

### path

**描述：** 项目根、userspace 与语义目录路径（返回 `pathlib.Path`）

#### get_project_root

`ProjectContext.path.get_project_root() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`
- **描述：** 推断并缓存项目根目录

#### get_venv_python / get_sys_python / get_python

`ProjectContext.path.get_venv_python() -> Path`  
`ProjectContext.path.get_sys_python() -> Path`  
`ProjectContext.path.get_python(*, allow_sys_fallback: bool = True) -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`
- **描述：**
  - `get_venv_python`：项目 `venv` 解释器路径（Windows `venv/Scripts/python.exe`，其它 `venv/bin/python`）。路径约定，文件未必存在；不 `resolve()`，避免 macOS venv 符号链接丢 site-packages。
  - `get_sys_python`：系统解释器（`sys._base_executable` / `base_prefix`；当前不在 venv 内时即本进程解释器）。
  - `get_python`：优先已存在的 venv 解释器。`allow_sys_fallback=True`（默认）时回退 `get_sys_python()`；`False` 且 venv 不存在时抛 `FileNotFoundError`。

#### get_core_root / get_userspace_root / resolve_userspace_target

`ProjectContext.path.get_core_root() -> Path`  
`ProjectContext.path.get_userspace_root() -> Path`  
`ProjectContext.path.bind_userspace_package(root: str | Path | None = None) -> Path`  
`ProjectContext.path.resolve_userspace_target(raw: str | Path | None = None) -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`（`resolve_userspace_target`：`0.6.x`；`bind_userspace_package`：`0.6.x`）
- **描述：**
  - `get_userspace_root`：运行时 SOT。优先级：`NEW_TEA_QUANT_USERSPACE_ROOT` → `NTQ_USERSPACE_ROOT` → `{project_root}/.ntq/userspace-path.json` → `{project_root}/userspace`。已配置路径即使目录尚不存在也直接返回，**不**静默回落。解析后会 `bind_userspace_package`，保证 `import userspace…` 落到该根（外置路径不再误用仓库内 `userspace/`）。
  - `bind_userspace_package`：把 `sys.modules["userspace"]` 的 `__path__` 绑到当前或指定根；路径变更后 `clear_userspace_cache` 会丢掉已缓存的 `userspace.*`。
  - `resolve_userspace_target`：仅安装 / BFF precheck。规范化为绝对路径并校验可写；`raw` 为空时沿用已有 json，否则默认 `<repo>/userspace`；失败抛 `ValueError` / `PermissionError`。

#### coerce_strategy_folder

`ProjectContext.path.coerce_strategy_folder(strategy_folder_or_rel: str | Path) -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.5.0`
- **描述：** 绝对 discovered folder 原样返回；相对 id 拼到 `userspace/strategies/`

#### get_backup_data_directory

`ProjectContext.path.get_backup_data_directory() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.5.0`
- **描述：** `userspace/system/backup/data/`

#### get_packages_root / get_data_package_directory / get_install_demo_package_directory

`ProjectContext.path.get_packages_root() -> Path`  
`ProjectContext.path.get_data_package_directory(kind="demo") -> Path`  
`ProjectContext.path.get_install_demo_package_directory() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`（分类型目录为后续增补）
- **描述：** `userspace/.ntq/packages/`；`packages/{demo|member|full}/`；`get_install_demo_package_directory` 等同 `get_data_package_directory("demo")`（`devcli.py ex` 导出与安装下载共用）

#### get_strategies_root / get_tags_root / get_series_relation_root

`ProjectContext.path.get_strategies_root() -> Path`  
`ProjectContext.path.get_tags_root() -> Path`  
`ProjectContext.path.get_series_relation_root() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.3.0`（series_relation 路径为后续增补）
- **描述：** `userspace/strategies/`；`userspace/tags/`；`userspace/modules/ntq_series_relation/series_relation/`

另有：`get_series_relation_directory` / `get_series_relation_settings_path` / `get_series_relation_results_directory`。

#### get_strategy_directory / get_tag_directory

`ProjectContext.path.get_strategy_directory(strategy_name: str) -> Path`  
`ProjectContext.path.get_tag_directory(tag_name: str) -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.3.0`
- **描述：** 指定策略 / Tag scenario 目录（Tag 用 `get_tag_directory`）

#### 策略仿真与扫描路径

`ProjectContext.path.get_strategy_simulation_price_directory(strategy_name) -> Path`  
`ProjectContext.path.get_strategy_simulation_portfolio_directory(strategy_name) -> Path`  
`ProjectContext.path.get_strategy_simulation_enum_directory(strategy_name) -> Path`  
`ProjectContext.path.get_strategy_scan_results_directory(strategy_name) -> Path`

- **类型：** `static`
- **状态：** `beta`
- **描述：** 策略仿真与扫描结果目录（PathManager 规范命名）

#### get_user_prefs_root

`ProjectContext.path.get_user_prefs_root() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **描述：** `userspace/system/prefs/` — 用户偏好与一次性状态（trace 同意、反馈开关、UI helper 关闭账本）。与 `get_user_config_root()`（default_config 合并）分离；不进 `.ntq/`（避免 `cgc` 清掉）。

#### 其他 path 辅助

同命名空间还提供系统库、备份、tmp、data_source / data_contract、assistant providers、策略仿真与扫描结果等路径构造（见 `core/namespaces.py` 中 `PathNamespace`）。状态均为 **`beta`**。

```python
from core.infra.project_context import ProjectContext

root = ProjectContext.path.get_project_root()
userspace = ProjectContext.path.get_userspace_root()
```

### config

**描述：** 默认配置与 userspace 覆盖的加载与合并

#### load_core_config

`ProjectContext.config.load_core_config(config_name: str, *, deep_merge_fields=None, override_fields=None) -> dict`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`
- **描述：** 合并 `core/default_config/{name}.json` 与 `userspace/config/{name}.json`；两侧皆无有效文件时返回 `{}`（不抛错）

#### load_database_config

`ProjectContext.config.load_database_config(database_type: str | None = None) -> dict`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`
- **描述：** 合并 database common / type 配置，并应用 `DB_*` 环境变量覆盖

#### load_data_config

`ProjectContext.config.load_data_config() -> dict`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`
- **描述：** 加载合并后的 `data.json`

#### load_ui_config / get_ui_dev_port / get_ui_bff_port / get_ui_listen_ports

`ProjectContext.config.load_ui_config() -> dict`  
`ProjectContext.config.get_ui_dev_port() -> int`  
`ProjectContext.config.get_ui_bff_port() -> int`  
`ProjectContext.config.get_ui_listen_ports() -> tuple[int, int]`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.2`（本分支扩展，不升号）
- **描述：** `ui.json`（`core/default_config` ⊕ userspace）：开发 FED 端口与 BFF 端口；launcher / setup / BFF / cli `uk` 共用。勿再经 `core.ui.ports`。

#### get_default_start_date / get_assumed_latest_completed_trading_date / get_use_sample_stock_list / get_default_market_id / get_decimal_places / get_adj_factor_event_decimal_places / get_database_type / get_simulation_results_max_stale_envs / get_workbench_db_max_versions / get_scan_results_max_versions

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.3.1`（assumed / sample）；`0.2.0`（start_date）；`0.5.0`（decimal / database_type 访问器）；`0.5.0`（retention 访问器，不 bump）
- **描述：** `data.json` 与 database 常用字段访问器；必填键缺省/非法值报错（`assumed_latest_completed_trading_date` / `use_sample_stock_list` 允许 null）。`simulation_results_max_stale_envs` 为过时 `env_fp` 组保留上限；`scan_results_max_versions` 为 scan 日期目录 keep-N。`workbench_db_max_versions` 为遗留键（工作台 DB 快照已退役，runtime 不再用它做清理）。详见 `docs/DATA_JSON.md`。

#### load_benchmark_stock_index_list

`ProjectContext.config.load_benchmark_stock_index_list() -> list[dict]`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.4.0`
- **描述：** 全局基准股票指数列表

#### merge_market_rules_dicts

`ProjectContext.config.merge_market_rules_dicts(core: dict, user: dict) -> dict`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.5.0`
- **描述：** 市场规则 JSON 专用合并；可作 `discovery.load_overridable_config(..., merge_fn=ProjectContext.config.merge_market_rules_dicts)`

### meta

#### core_version / core_info

`ProjectContext.meta.core_version() -> str | None`  
`ProjectContext.meta.core_info() -> dict | None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.4.0`
- **描述：** 读取 `core/system.json`（与 `core.system` 同源文件；本门面不 import `core.system`）

### cache

#### clear_userspace_cache

`ProjectContext.cache.clear_userspace_cache() -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.0`
- **描述：** 清理 userspace 路径缓存

### discovery

#### discover_configs

`ProjectContext.discovery.discover_configs(domain: str = "", *, pattern: str = "*.json") -> list[str]`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.4.0`
- **描述：** 扫描 core / userspace 下 domain 的配置 id（无后缀），并集排序

#### load_overridable_config

`ProjectContext.discovery.load_overridable_config(domain, config_id, *, merge_fn=None, deep_merge_fields=None, override_fields=None, file_type="json") -> dict`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.4.0`
- **描述：** 加载可覆盖配置；两侧皆无有效文件时抛出 `OverridableConfigNotFoundError`
- **注意：** 通用目录树文件发现 `find_in_tree` 已迁至 `core.infra.discovery`（`Discovery.file.find_in_tree`），不在本模块暴露。
- **举例：**

```python
from core.infra.project_context import ProjectContext
from core.infra.project_context.contracts import OverridableConfigNotFoundError

cfg = ProjectContext.discovery.load_overridable_config(
    "markets",
    "china_a_stock",
    merge_fn=ProjectContext.config.merge_market_rules_dicts,
)
```

---

## types

**描述：** 与 `contracts` 同源的类型与常量挂载点（`TypesNamespace`）

| 符号 | 说明 |
|------|------|
| `OverridableConfigNotFoundError` | 可覆盖配置未找到 |
| `DiscoveredConfig` | 配置路径发现结果 dataclass |
| `MergeFn` | 自定义合并函数类型 |
| `DEFAULT_DUCKDB_DOMAINS` / `DUCKDB_DOMAIN_FILES` / `SUPPORTED_DB_TYPES` | DuckDB 域默认与支持类型 |
| `DATA_PACKAGE_KINDS` | 静态数据包类型 `demo` / `member` / `full` |
| `MEMBERSHIP_TOKEN_FILE_NAME` | 会员凭证文件名（与 path API 同源） |

```python
from core.infra.project_context import ProjectContext

err = ProjectContext.types.OverridableConfigNotFoundError
kinds = ProjectContext.types.DATA_PACKAGE_KINDS
```

---

## contracts

| 符号 | 说明 |
|------|------|
| `OverridableConfigNotFoundError` | 可覆盖配置未找到（`FileNotFoundError` 子类） |
| `DiscoveredConfig` | 配置路径发现结果 dataclass |
| `DEFAULT_DUCKDB_DOMAINS` / `DUCKDB_DOMAIN_FILES` / `SUPPORTED_DB_TYPES` | DuckDB 域默认与支持类型 |
| `DATA_PACKAGE_KINDS` | 静态数据包类型元组 |
| `MEMBERSHIP_TOKEN_FILE_NAME` | 会员凭证文件名 |

```python
from core.infra.project_context.contracts import (
    DATA_PACKAGE_KINDS,
    DEFAULT_DUCKDB_DOMAINS,
    MEMBERSHIP_TOKEN_FILE_NAME,
    OverridableConfigNotFoundError,
)
```
