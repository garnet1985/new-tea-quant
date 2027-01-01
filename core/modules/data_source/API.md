# Data Source API 文档

**模块：** `modules.data_source` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `DataSourceManager`；扩展类型从 [`contracts.py`](./contracts.py) 导入。Userspace 子类化 **`DataSourceHooks`**（框架再包成引擎内部 `BaseHandler`）；高级管线可直接用 `BaseHandler` / `map_columns`。

---

## DataSourceManager

**描述：** 配置驱动的数据抓取与 renew 编排

### renew

`DataSourceManager.renew(table_name=None, *, force=False) -> None`

- **状态：** `beta`
- **描述：** CLI / 脚本统一 renew 入口
- **参数：**
  - `table_name`：绑定表名（如 `sys_data_stock_klines`）或 data source key；`None` = 全部已启用
  - `force`：强制从默认起点重拉，跳过日缓存

### resolve_renew_target

`DataSourceManager.resolve_renew_target(table_or_source) -> str`

- **状态：** `beta`
- **描述：** 表名或 key → mapping 中的 data source key；找不到则 `ValueError`（含可选列表提示）

### list_renew_targets

`DataSourceManager.list_renew_targets() -> List[Dict[str, str]]`

- **状态：** `beta`
- **描述：** 已启用目标列表；每项含 `source`、`table`

### format_renew_targets_help

`DataSourceManager.format_renew_targets_help() -> str`（classmethod）

- **状态：** `beta`
- **描述：** 格式化可选表名 / key，供 CLI 报错提示

### get_data_end_meta / resolve_freshness_end_date

`DataSourceManager.get_data_end_meta(data_manager=None) -> dict`（staticmethod）  
`DataSourceManager.resolve_freshness_end_date(data_manager=None) -> str`（staticmethod）  
`DataSourceManager.get_data_end_meta_light() -> dict`（staticmethod）

- **状态：** `beta`
- **描述：** 有效结束日摘要（供 scan UI）：renew 截止走真实日历；`assumed_latest_completed_trading_date` 仅作计算侧展示。跨模块入口，勿 deep-import `catalog.freshness_probe`

### fetch_catalog_page / fetch_freshness

`DataSourceManager.fetch_catalog_page(page, limit) -> (items, total, data_end)`（staticmethod）  
`DataSourceManager.fetch_freshness(source_names=None) -> (status_by_source, data_end)`（staticmethod）

- **状态：** `beta`
- **描述：** UI 数据源列表与懒加载新鲜度（实现在 `catalog/ui_catalog`）。BFF 只薄封装。状态按上次成功更新和 `renew.update_every` 判断；`updated_through` 仍是数据日期。

### read_renew_ui_status / read_renew_ui_tasks / read_renew_ui_progress

`DataSourceManager.read_renew_ui_status() -> dict`（staticmethod）  
`DataSourceManager.read_renew_ui_tasks() -> list[dict]`（staticmethod）  
`DataSourceManager.read_renew_ui_progress() -> dict`（staticmethod）

- **状态：** `beta`
- **描述：** Renew UI 任务栏与 Progress 投影（实现在 `service/renew_ui`）。BFF launcher 只拼 JobPipeline/`_ACTIVE` 壳，勿 deep-import `run_status` / Progress

### clear_finished_runs

`DataSourceManager.clear_finished_runs(parent=None) -> list[str]`（staticmethod）

- **状态：** `beta`
- **描述：** 删除已结束的 `run-*` 状态目录（`renew --clear-logs`）。正在跑的目录保留；返回已删目录名列表

### task_catalog / sources_needing_renew

`DataSourceManager.task_catalog(*, force=False) -> list[dict]`  
`DataSourceManager.sources_needing_renew() -> list[str]`

- **状态：** `beta`
- **描述：** CLI `renew list --json` 任务清单；BFF / agent 判断哪些源尚需 renew（依赖序）。只含内置源（自定义源不进一键）。启用的 ``ONE_CLICK_ALWAYS_RENEW_KEYS``（如 ``adj_factor_event``）始终纳入，不因 freshness 已跟上而跳过

### scaffold_user_handler / write_user_handler_files / apply_mapping_entry / validate_user_handler

`DataSourceManager.scaffold_user_handler(*, key, hooks_class_name=None) -> dict`（staticmethod）  
`DataSourceManager.write_user_handler_files(*, key, handler_py="", settings_py="") -> dict`（staticmethod）  
`DataSourceManager.apply_mapping_entry(*, key, handler, is_enabled=True, depends_on=None, weight=None) -> dict`（staticmethod）  
`DataSourceManager.validate_user_handler(*, key) -> dict`（staticmethod）

- **状态：** `beta`
- **描述：** Userspace handler 脚手架与校验（实现在 `user_handlers`）。`key` 对 scaffold/write 为 handlers 相对目录；对 apply/validate 为 mapping 扁平名。不执行 renew。
### catalog / provider（跨模块辅助）

- **状态：** `beta`
- **描述：** 收口原 `catalog.*` 深路径；BFF、devtools 请走 Facade。样本股票宇宙见 `DataManager.sample_universe`
- **常用：**
  - `get_provider` / `discover_provider_classes`
  - `fetch_real_world_latest_completed_trading_date` / `ensure_calendar_real_world_fetcher_registered`
  - `evaluate_update_status` / `summarize_provider_auth` / `min_rate_limit_per_minute`
  - `builtin_source_keys` / `default_display_names`
  - `discover_mappings` / `discover_config`（实例方法）

### execute

`DataSourceManager.execute(sources=None, *, force=False)`

- **状态：** `beta`
- **描述：** 发现 mapping/config/handler → 拓扑调度执行。推荐日常用 `renew`；本方法供多源或内部调度
- **参数：**
  - `sources`：仅这些 data source key；`None` = 全部已启用
  - `force`：同 `renew`

**举例：**

```python
from core.modules.data_source import DataSourceManager

mgr = DataSourceManager()
mgr.list_renew_targets()
mgr.renew(table_name="sys_data_stock_klines")
mgr.renew(table_name="stock_klines", force=True)
```

---

## contracts

| 符号 | 说明 |
|------|------|
| `BaseProvider` | 外部 API Provider 基类 |
| `DataSourceHooks` | **Userspace 扩展面**：生命周期钩子基类（mapping 中登记的类须是其子类） |
| `BaseHandler` | **引擎内部** Handler；测试 / 高级自定义管线可用；日常扩展勿直接子类化 |
| `ApiJob` / `ApiJobBundle` | 抓取 job 契约 |
| `DataSourceConfig` / `ApiConfig` | handler config 契约 |
| `NormalizationHelper` | handler 规范化工具模块（`apply_field_mapping` / `result_to_records` 等） |
| `map_columns` | DataFrame 列映射（crawl handlers 等勿深导入 `service.pipeline`） |
| `UpdateMode` | renew 模式枚举 |
| `ProviderError` | Provider 调用统一异常（`BaseProvider.handle_error`） |

Handler 阶段钩子以实现为准；生产 / userspace 代码勿 deep-import `service/` / `catalog/`。跨模块请用 `DataSourceManager`（含 freshness / sample pool / provider / catalog 辅助）与 `contracts`。
