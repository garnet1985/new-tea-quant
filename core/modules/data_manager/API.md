# Data Manager API 文档

**模块：** `modules.data_manager` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `DataManager`；`BaseTableNames` 从 [`contracts.py`](./contracts.py) 导入。  
领域服务经属性访问（如 `DataManager.calendar`），**不**从包根导出。实现位于本模块内部，禁止 deep-import。

---

## DataManager

**描述：** 统一数据访问门面（进程内默认单例）

### __init__ / initialize

- **类型：** 构造 / 实例方法
- **状态：** `beta`
- **描述：** 构造时幂等 `initialize()`（锁保护）；默认单例，`force_new=True` 可破例。主库已关闭时再次构造或 `initialize()` 会重新打开连接
- **参数（构造）：**
  - `db`：可选已有 `DatabaseManager`
  - `is_verbose`：日志详细度
  - `force_new`：强制新实例（测试/隔离）

### get_instance / reset_instance

- **类型：** `classmethod`
- **状态：** `beta`
- **描述：** 读当前单例 / 清空单例（测试用）

### list_tables

`DataManager().list_tables() -> list[str]`

- **状态：** `beta`
- **描述：** 已发现并注册的逻辑表名（排序）。CLI：`python cli.py list tables`

### rediscover_tables

`DataManager().rediscover_tables() -> None`

- **状态：** `beta`
- **描述：** 重新扫描 `core/tables`、`userspace/extension/tables` 与已启用 custom 模块的 `core/tables`，并刷新 `_table_cache`。跨模块（如 data_source 加载 schema）请用本方法，勿调用 `_discover_tables`

### get_table / register_table

- **状态：** `beta`
- **描述：** 按逻辑表名取已注册 Model 实例；从「表目录」（含 `schema.py`/`model.py`）注册

### scaffold_user_table / write_user_table_files / validate_user_table / ensure_user_table

`DataManager.scaffold_user_table(*, key, kind="data", table_name=None) -> dict`（staticmethod）  
`DataManager.write_user_table_files(*, key, schema_py="", model_py="") -> dict`（staticmethod）  
`DataManager().validate_user_table(*, key) -> dict`  
`DataManager().ensure_user_table(*, key) -> dict`

- **状态：** `beta`
- **描述：** userspace 自定义表用例。默认写 `userspace/extension/tables`；指定 custom 模块时写该模块 `core/tables`。表名须 `cust_{kind}_*`；拒绝 `sys_*` / 污染 `core/tables`。实现在模块内 `user_tables`，BFF/CLI/agent 只薄封装。`ensure_user_table` 内部再调 Model 物理 `create_table()`

### describe_table / list_tables_by_owner

`DataManager().describe_table(*, table_name) -> dict`  
`DataManager().list_tables_by_owner(*, owner="all") -> dict`

- **状态：** `beta`
- **描述：** 只读表摘要 / 按 `all|sys|cust` 过滤已注册表名

### export_adj_factor_events_csv

`DataManager().export_adj_factor_events_csv(*, base_date=None, start_date=None, end_date=None, file_path=None) -> dict`

- **状态：** `beta`
- **描述：** 导出 `sys_data_adj_factor_events` 到 CSV。返回 `{ok, path, rows, start, end}`（失败时 `ok=False` + `error`）。CLI `export_adj_factor` 只打印

### get_physical_table_name

- **状态：** `beta`
- **描述：** 逻辑名 → 物理名（如 PostgreSQL `schema.table`）

### normalize_delist_date

`DataManager.normalize_delist_date(raw) -> str | None`（staticmethod）

- **状态：** `beta`
- **描述：** 将源数据占位退市日（`0` / `0.0`）视为未退市；跨模块入口

### register_calendar_real_world_fetcher

`DataManager.register_calendar_real_world_fetcher(fetcher) -> None`（staticmethod）

- **状态：** `beta`
- **描述：** 注入日历 real-world 网络探测（`Callable[[], tuple[date, provider] | None]`）。通常由 `DataSourceManager` 在导入/构造时注册；DM 不依赖 DS

### attach_data_service

`DataManager.attach_data_service() -> DataService`

- **状态：** `beta`
- **描述：** 绑定 / 重建领域 `DataService`（worker 子进程、DuckDB pool resume）。跨模块勿 deep-import `core.data_services.DataService`

### ensure_duckdb_pool_holder_resolver

`DataManager.ensure_duckdb_pool_holder_resolver() -> None`（classmethod）

- **状态：** `beta`
- **描述：** 向 `infra.db` 注册 holder 解析（单例 / 可选新建），避免 infra import `DataManager`。包导入与构造时自动调用

### ensure_restored_after_worker_pool

`DataManager.ensure_restored_after_worker_pool(data_mgr=None) -> DataManager | Any`（classmethod）

- **状态：** `beta`
- **描述：** ProcessPool / 中断后恢复主进程 DM + DB 的应用层入口

### bind_as_default_instance

`DataManager.bind_as_default_instance() -> None`

- **状态：** `beta`
- **描述：** DuckDB pool resume 后把本实例挂回进程单例（供 infra duck-type 调用）

### bind_prepared_database

`DataManager.bind_prepared_database(db, *, is_verbose=False) -> DataManager`（classmethod）

- **状态：** `beta`
- **描述：** 用已经连好的 `DatabaseManager` 建本进程门面并挂成单例。不建表、不等待主进程 DuckDB、不同步指数列表。回测 worker 只读连接走这里，不走 `initialize`。

### 领域服务（属性）

| 属性 | 说明 |
|------|------|
| `stock` | 列表（含 filter DSL）、K 线原语、tag 写 |
| `calendar` | 交易日历（CalendarService） |
| `index` | 指数列表配置同步（业务行读走 data_contract） |
| `db_cache` | 仿真/工作台等缓存表 |
| `backup_restore` | 跨表备份与恢复 |
| `service` | `DataService` 容器（与上列属性同源） |

macro / sw / 财务 / ST 等业务行读已上交 `data_contract`（`ContractIssuer` + `DATA_KEY`）。

**举例：**

```python
from core.modules.data_manager import DataManager

dm = DataManager(is_verbose=True)
klines = dm.stock.kline.load("000001.SZ", term="daily")
# 每行形状见 strategy/docs/PRICE_LAYERS.md §2：
# 顶层 OHLC = qfq；row["raw"] / row["hfq"]（raw×F）/ row["adj_factor"]
# 未复权用 load_raw
open_dates = dm.calendar.load_open_dates("20240101", "20241231")

# 多维度股票池过滤（策略 data.stock_list_filter 经此 API）
ids = dm.stock.list.filter_ids(
    include={"market": ["SSE", "SZSE"], "list_status": ["L"]},
    exclude={"industry": ["银行"]},
    universe=None,  # 或先给定候选 id 列表
)
```

### stock.list.filter_ids

`DataManager().stock.list.filter_ids(*, include=None, exclude=None, universe=None, order_by="id") -> list[str]`

- **状态：** `beta`
- **描述：** 按维度 include/exclude 过滤股票 id。同维 OR、多维 AND；先 include 再 exclude。维度：`area` / `industry` / `board` / `market` / `list_status`。
- **参数：**
  - `include` / `exclude`：`dict[dim, list[value]]`；省略或空不约束
  - `universe`：可选候选 id；非空时与结果取交

### stock.list.load_filter_options

`DataManager().stock.list.load_filter_options(dim=None, *, alive_only=True) -> dict[str, list[dict]]`

- **状态：** `beta`
- **描述：** 列出 `stock_list_filter` / `filter_ids` 可用选项。每项含 `value`（可写入 settings）；industry / market 可含 `code`。CLI：`python cli.py list stock.area`（见 `modules.cli`）。
- **参数：**
  - `dim`：单维；省略返回全部维度
  - `alive_only`：字典表（area/board/market）是否仅 `is_alive=1`

### sample_universe（嵌套）

`DataManager.sample_universe`（namespace；实现类不从包根导出）

- **状态：** `beta`
- **描述：** 开发样本股票宇宙。由 `data.json` 的 `use_sample_stock_list` 开关 + `core/dev/sample_stock_list/stratified_N.csv` 决定系统内保留哪些股票。抓取侧与写库过滤消费此宇宙；`ListService` 读路径信任 DB。
- **常用：**
  - `count()` / `ids()` / `is_active()` / `csv_path(count)` / `directory()` / `invalidate_cache()`
  - `slice_stock_list(rows)` / `slice_stock_list_in_dependencies(deps)`
  - `filter_records(records, schema)` / `filter_paired(main, raw)` / `prune(data_manager)`
  - `DEFAULT_COUNT`（分层 CSV 默认规模）

**举例：**

```python
from core.modules.data_manager import DataManager

rows = DataManager.sample_universe.slice_stock_list(full_list)
ids = DataManager.sample_universe.ids()
```

---

## contracts

| 符号 | 说明 |
|------|------|
| `BaseTableNames` | 与 `core/tables` schema.name 对齐的 `sys_*` 枚举（定义在 `base_tables.py`，经 contracts 再导出；UT 校验 ⊆ schema） |
| `TagDataService` | Tag 域 DB 服务类；首选 `DataManager().stock.tags`，tag 等模块仅类型/静态方法经此导入 |
| `TagDbUnavailable` | ProcessPool 期间主库不可用异常（tag flush 延后写入） |
| `normalize_delist_date` | 退市日占位清洗；`DataManager.normalize_delist_date` 与此同源 |
