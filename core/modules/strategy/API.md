# Strategy API 文档

**模块：** `modules.strategy` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)。Version / 指纹见 [docs/VERSIONING.md](./docs/VERSIONING.md)。

**公开约定：** 包根仅导出 `Strategy`；hooks / 枚举 / 共享数据类从 [`contracts.py`](./contracts.py) 导入。

**身份参数：** Facade 上优先写 `key_or_id`（= 磁盘 `meta.key` / 相对路径 = 进度字段 `strategy_key`）。BFF 路由历史名 `strategy_name` 取值相同，不另做兼容别名。

---

## Strategy

**描述：** 策略 Facade — scan / simulate（enum · price · portfolio）/ decision / discovery

### scan

`Strategy.scan(key_or_id: str | None = None, *, demo: bool = False) -> dict`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 机会扫描；委托 `ScannerPipeline.scan`
- **参数：**
  - `key_or_id`：策略 key / 相对路径；`None` 时行为由扫描管线决定
  - `demo`：演示模式

### scan_page_context / scan_readiness / scan_block_reason / scan_default_demo / scan_run

`Strategy.scan_page_context() -> dict`  
`Strategy.scan_readiness(key_or_id: str, *, demo: bool = False) -> dict`  
`Strategy.scan_block_reason(*, demo: bool = False) -> str`  
`Strategy.scan_default_demo() -> bool`  
`Strategy.scan_run(key_or_id: str, *, progress_id: str, demo: bool = False, force: bool = False) -> None`

- **状态：** `beta`
- **描述：** 工作台扫描。读模型在 `ScannerPipeline`（page_context / readiness / block_reason）；`scan_run` 写 `ScanProgress` 后调用 `ScannerPipeline.run`。CLI 用 `scan`（可多策略、无进度文件）。BFF 只负责线程与单飞锁。落盘 `{strategy}/results/scan/{YYYYMMDD}/`（`scan_summary.json` + 有机会时 `opportunities.csv`），读写走 `ArtifactStore.scan_at`。

### simulate

`Strategy.simulate(key_or_id: str, *, kind: SimulateKind | str = SimulateKind.ENUMERATE, ignore_cache: bool = False, runtime_settings: dict | None = None, version_id: str | None = None) -> dict`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 统一模拟入口（指纹 → 磁盘 `simulations/meta.json` registry → Pipeline）；`kind=full` 暂不支持（`ValueError`）。只做回测，不写归因。主号由回测分配；`version_id` 可钉到主号或归因副本 `{vid}-attr{n}`。规则见 [docs/VERSIONING.md](./docs/VERSIONING.md)。
- **参数：**
  - `key_or_id`：策略标识（须已启用）
  - `kind`：`enum` / `price` / `portfolio`（或对应 `SimulateKind`）
  - `ignore_cache`：跳过磁盘 cache 命中（仍按双指纹写入已有 vid，不新开号）
  - `runtime_settings`：运行时覆盖 settings（参与指纹）
  - `version_id`：可选；战役归因写入副本时传入
- **返回：** 目标 step 槽位 dict（如 `enum` / `price` / `portfolio`）+ 顶层 `version_id`（字符串）。cache hit 时直接返回已存在 step 产物摘要（`success` / `output_dir` / `version_id`）；UI 指标由 BFF `report_hydrate` 从 `overall_report.json` 补全。
- **环境失效：** registry 中 `env_fp` 与当前运行环境不一致时不可 cache hit（配置相同也会 miss 并新建 version）；BFF 读 version 时返回 `env_invalid: true`。
- **强制重跑：** `ignore_cache=True`（CLI `--force` / UI 本步已完成再跑）只跳过 **本步** cache 命中，强制重算本步。price/portfolio 的上游 enum：**指纹能对上仍复用**；对不上才前置重跑 enum。命中键 `(execute_fp, env_fp)` 不变则 **写入同一 `version_id`**，复写本步时清下游。禁止为同一双指纹再 allocate 一个号。
- **磁盘布局：** `{strategy}/results/simulations/{version_id}/{enum|price|portfolio}/`；索引在 `simulations/meta.json`（`registry` + `next_version_id`）；`{version_id}/` 归档 `settings.json` / `effective_settings.json` / `scope.json`。过时 `env_fp` 超出 `retention.simulation_results_max_stale_envs` 时整组删除（含对应归因组）。

### enumerate / price_factor / portfolio

`Strategy.enumerate(key_or_id, ignore_cache=False, runtime_settings=None) -> dict`  
`Strategy.price_factor(key_or_id, ignore_cache=False, runtime_settings=None) -> dict`  
`Strategy.portfolio(key_or_id, ignore_cache=False, runtime_settings=None) -> dict`

- **状态：** `beta`
- **描述：** `simulate` 的薄封装（分别对应 `SimulateKind.ENUMERATE` / `PRICE_FACTOR` / `PORTFOLIO`）

### decision_open / decision_list / decision_delete / decision_repl

`Strategy.decision_open(key_or_id, *, version_id=None, session_id=None, new_session=False)`  
`Strategy.decision_list(key_or_id, *, version_id=None) -> dict`  
`Strategy.decision_delete(key_or_id, session_id, *, version_id=None) -> dict`  
`Strategy.decision_repl(key_or_id, *, version_id=None, session_id=None, new_session=False) -> int`

- **状态：** `beta`
- **描述：** 决策者（当前策略 `portfolio` 回放）。须已有机会盘点 version（默认当前 `settings.py` 指纹，与 `so` 相同）。不是 `SimulateKind`，不进指纹缓存。磁盘 `{vid}/decision/{dm_id}/`。CLI：`sd` / `sdl` / `sdd`。口径见 [docs/notes/DECISION_MAKER.md](./docs/notes/DECISION_MAKER.md)。

### list_strategies / list_enabled_strategies / list_enabled_keys / list_strategy_infos

`Strategy.list_strategies(*, strategies_root: str | None = None) -> list[str]`  
`Strategy.list_enabled_strategies(*, strategies_root: str | None = None) -> list[str]`  
`Strategy.list_enabled_keys() -> list[str]`  
`Strategy.list_strategy_infos(*, enabled_only: bool = False) -> list[dict]`

- **状态：** `beta`
- **描述：** 已发现 / 已启用策略 id（`unique_relative_path`）列表；`list_enabled_keys` 为启用策略的 `meta.key`；`list_strategy_infos` 一次返回元数据字典（含 `folder` / `key` / `is_enabled` 等）。`strategies_root` 预留，当前用 ProjectContext 策略根

### find / get_strategy_info

`Strategy.find(key_or_id: str, *, enabled_only: bool = False) -> dict | None`  
`Strategy.get_strategy_info(key_or_id: str, *, strategies_root: str | None = None) -> dict | None`

- **状态：** `beta`
- **描述：** 按 `meta.key` 或相对路径查找元数据；不存在返回 `None`。`get_strategy_info` 等价于 `find(..., enabled_only=False)`（含 `relative_path` / `unique_relative_path` / `key` / `is_enabled` / `display_name` / `folder` / `settings`）

### resolve / resolve_path / resolve_folder / is_valid_path

`Strategy.resolve(key_or_id: str) -> str`  
`Strategy.resolve_path(key_or_id: str) -> str`  
`Strategy.resolve_folder(key_or_id: str) -> Path`  
`Strategy.is_valid_path(relative_path: str) -> bool`

- **状态：** `beta`
- **描述：** key/path → 稳定身份 `meta.key`（缺 key 时回落 path；DB / 进度 / UI 用）；→ userspace 相对 path（打包与路径型 API）；→ 绝对目录（未入库回落 coerce）；脚手架路径段机器可读校验

### load_price_entity_investments / price_overall_report_path

`Strategy.load_price_entity_investments(version_dir: Path, entity_id: str) -> list`  
`Strategy.price_overall_report_path(version_dir: Path) -> Path`

- **状态：** `beta`
- **描述：** 读取 price_factor 产物（实体 investments / overall_report 路径）。Scan 分发时可经 enrichment 组装 `context["price_history"]`；跨模块勿 deep-import `report_manager`

### present_report

`Strategy.present_report(kind: SimulateKind | str, output_dir: str | Path, *, stream=None) -> None`

- **状态：** `beta`
- **描述：** 从 `output_dir` 展示 enum / price / portfolio 终局摘要（CLI 模拟结束后）；勿 deep-import 各引擎 `ReportManager`

### attribute_enumerate / attribute_price / attribute_portfolio / present_campaign

`Strategy.attribute_enumerate(key_or_id: str | Path, *, ignore_cache: bool = False) -> dict`  
`Strategy.attribute_price(key_or_id: str | Path, *, ignore_cache: bool = False) -> dict`  
`Strategy.attribute_portfolio(key_or_id: str | Path, *, ignore_cache: bool = False) -> dict`  
`Strategy.present_campaign(report: dict | str | Path, *, stream=None) -> None`

- **状态：** `beta`
- **描述：** 读 `attribution.py` 按层对照旋钮并归因。须已有当前 settings 对应的主 version（先 `se` / `sp` / `so`），否则拒绝。对照格写入副本 `{vid}-attr{n}`，不 bump `next_version_id`。报告写 `results/attribution/{n}/enum|price|portfolio/`。默认每次只改一个路径；`joint_sweep` 为指定轴的小矩阵。CLI：`sea` / `spa` / `soa`（`-f` 即 `ignore_cache`）。勿 deep-import analyzer pipeline。主路径见 `docs/ARCHITECTURE.md`，细则见 `docs/CONCEPTS.md`。

### rolling / present_rolling

`Strategy.rolling(key_or_id: str | Path, *, ignore_cache: bool = False) -> dict`  
`Strategy.present_rolling(report: dict | str | Path, *, stream=None) -> None`

- **状态：** `beta`
- **描述：** 读 `rolling.py` 的窗口，用当前设置再跑机会盘点、价格和资金。须已有当前 settings 对应的主 version，且三层产物都在，否则拒绝。窗口写入 `{vid}-roll{n}`，不 bump `next_version_id`，不进版本列表。一份对照报告写 `results/simulations/{vid}/rolling/report.json`，只和该主 version 比差值。CLI `sr`（`-f` 即 `ignore_cache`）。一次跑完三层回测是 `sim`。

### resolve_simulation_output_dirs

`Strategy.resolve_simulation_output_dirs(strategy_name: str, *, step: str, slot: dict | None = None, workbench_version: int = 0) -> list[Path]`

- **状态：** `beta`
- **描述：** 返回 enum / price / portfolio 的绝对 version-dir 候选列表（BFF hydrate / 报告 ref 用）

### prune_simulation_results / prune_scan_results

`Strategy.prune_simulation_results(key_or_id: str, *, env_fp: str, max_stale_envs: int | None = None) -> dict`  
`Strategy.prune_scan_results(key_or_id: str, *, max_versions: int | None = None) -> dict`  
`Strategy.delete_simulation_version(key_or_id: str, version: int | str) -> dict`

- **状态：** `beta`
- **描述：** 仿真清理按 **过时 `env_fp` 整组**。当前环境不拆组、不设份数上限。过时环境最多留 `data.json` → `retention.simulation_results_max_stale_envs`（可被 `userspace/config/data.json` 覆盖），超出则删最旧一组的全部 `{vid}/` 以及对应 `results/attribution/{n}/`。`simulate` / 战役结束时自动 prune。Scan 仍按日期目录 keep-N（`scan_results_max_versions`）。删单 version 用 `delete_simulation_version`（CLI `sdv`、BFF `DELETE …/version/:id/cache`）；批量清磁盘用 `TempCleanup.clear_backtest_results_disk` 或 `ArtifactRetention.clear_all`。`delete_simulation_version` 的 `version` 接受 `3` / `v3`，只删产物目录与 registry，不改 `settings.py`。

### export_package / import_package

`Strategy.export_package(target: str, *, output_path: str | None = None) -> int`  
`Strategy.import_package(package_path: str, *, force: bool = False, skip_existing: bool = False, dry_run: bool = False) -> int`

- **状态：** `beta`
- **描述：** 策略交流包导出 / bundle 导入（退出码）；供 CLI / system shell 使用，勿 deep-import `PackageCli`

### scaffold_from_template / apply_settings_patch / validate_artifact

`Strategy.scaffold_from_template(raw_path: str) -> dict`  
`Strategy.apply_settings_patch(*, key, strategy_py="", settings_py="", attribution_py="") -> dict`  
`Strategy.validate_artifact(*, key: str) -> dict`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** userspace 策略制品用例（实现在 `artifact_ops`）。CLI/agent 只薄封装。脚手架写 `strategies/_template/empty_strategy`，`meta.key` 为完整相对路径。

### write_user_rolling / validate_user_rolling / read_rolling_report

`Strategy.write_user_rolling(*, key: str, rolling_py: str) -> dict`  
`Strategy.validate_user_rolling(*, key: str) -> dict`  
`Strategy.read_rolling_report(*, key: str) -> dict`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 覆盖/校验策略目录 `rolling.py`（`rolling = { windows: [...] }`）；读当前主 version 的滚动对照 `report.json`。Agent：`strategy_ops`（`action=write_rolling` / `action=validate_rolling`）/ `read_rolling_report`。

### fetch_workbench_latest / fetch_workbench_by_version / list_workbench_versions

`Strategy.fetch_workbench_latest(strategy_name) -> dict | None`  
`Strategy.fetch_workbench_by_version(strategy_name, version: int) -> dict | None`  
`Strategy.list_workbench_versions(strategy_name, *, limit=10) -> list[dict]`  
`Strategy.parse_workbench_version_id(version_id) -> int | None`  
`Strategy.workbench_ui_flags(strategy_name, row) -> dict[str, bool]`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 工作台磁盘 snapshot 读模型（registry / settings 层 / step 槽位）。BFF 经门面读取后再 hydrate `result_report` UI metrics；勿 deep-import `WorkbenchSnapshots` / `VersionMetaStore`

### resolve_default_enabled_key / parse_version_spec / probe_attribute_status / verify_settings_restore_fingerprint / clear_all_simulation_results / export_package_zip

`Strategy.resolve_default_enabled_key(explicit=None) -> dict`  
`Strategy.parse_version_spec(raw) -> (name, version_int)`  
`Strategy.probe_attribute_status(strategy_name, norm_step) -> dict`  
`Strategy.load_attribution_report(*, strategy_name, normalized_step, group_id) -> dict`  
`Strategy.verify_settings_restore_fingerprint(name, version, settings_snapshot) -> str | None`  
`Strategy.clear_all_simulation_results() -> dict`  
`Strategy.export_package_zip(key_or_name, *, scope="bundle") -> (bytes, filename)`  
`Strategy.preview_package_import(blob, policy) -> dict` / `Strategy.import_package_blob(blob, policy)`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** CLI 默认策略 / `策略:版本` 解析、归因按钮探测、恢复指纹校验、全量清理、BFF 包导入导出。勿 deep-import Discovery/Artifact/Fingerprint/package

### load_overall_report_ui / load_entity_list_ui / step_dir_has_entity / load_price_* / load_enum_entity_results / describe_enumerate_progress_hint

`Strategy.load_overall_report_ui(step, output_dir) -> dict | None`  
`Strategy.load_entity_list_ui(step, output_dir) -> dict | None`  
`Strategy.step_dir_has_entity(step, output_dir, entity_id) -> bool`  
`Strategy.enum_entity_has_data` / `price_entity_has_investments`  
`Strategy.load_price_investments` / `load_price_goals` / `load_enum_entity_results`  
`Strategy.describe_enumerate_progress_hint() -> str`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 工作台报告产物读 IO（实现在 `report_io`）与 CLI 枚举进度文案。BFF hydrate/report 勿 deep-import ArtifactStore / PriceFactorStore / EnumResultsManager

### load_sim_series_points

`Strategy.load_sim_series_points(item, *, start_date="", end_date="", resolve_folder=None) -> (points, meta)`

- **类型：** `staticmethod`
- **状态：** `beta`
- **引入版本：** `0.12.3`
- **描述：** 从 portfolio equity / price cum_exit_roi 产物读 `(date, value)` 点列；失败抛 `contracts.StrategySimLoadError`。series_relation 经此调用，勿 deep-import ArtifactStore

### get_pipeline_progress / get_scan_progress / seed_* / bind_pipeline_progress / load_hooks_class

`Strategy.get_pipeline_progress(strategy_key, pipeline_id, *, apply_stale=True) -> dict | None`  
`Strategy.get_scan_progress(strategy_key, job_id) -> dict | None`  
`Strategy.seed_pipeline_progress(strategy_key, pipeline_id, *, pipeline_name, pipeline_description=None) -> None`  
`Strategy.bind_pipeline_progress(strategy_key, pipeline_id)`  
`Strategy.load_pipeline_progress(strategy_key, pipeline_id)`  
`Strategy.pipeline_progress_description(pipeline_name) -> str`  
`Strategy.attribute_pipeline_name() -> str` / `Strategy.rolling_pipeline_name() -> str`  
`Strategy.seed_scan_progress(...)` / `Strategy.fail_scan_progress(...)`  
`Strategy.load_hooks_class(strategy_folder, strategy_key)`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 跨模块进度轮询与启动登记、hooks 加载。agent / BFF 经此调用，勿 deep-import `core.services.progress` / hooks_loader

**举例：**

```python
from core.modules.strategy import Strategy
from core.modules.strategy.contracts import SimulateKind

names = Strategy.list_strategies()
info = Strategy.find("demo_strategy", enabled_only=True)
Strategy.scan("demo_strategy")
Strategy.simulate("demo/random/random_v1_null_baseline", kind=SimulateKind.ENUMERATE)
```

---

## contracts

| 符号 | 说明 |
|------|------|
| `StrategyHooks` / `StrategyContext` / `Records` / `Series` / `CalendarSlice` / `Opportunities` / `StrategyInfo` | userspace hook 契约。用法专文（用户/AI）：[strategy USER_GUIDE](./USER_GUIDE.md)。`is_opportunity(ctx, records) -> bool`；`ctx.core` 读 `settings.core`；`ctx.state` 跨日、`ctx.capture` 归因。`Series`/`Records`/`CalendarSlice`/`Opportunities` 快捷见该文 |
| `Opportunity` / `Investment` / `Lifecycle` / `EnumResult` | 引擎共享数据类；`Opportunity.signal_snapshot` 为归因用决策现场记录 |
| `GoalAchievementRow` / `PriceInvestmentRow` | 价格层产物行（BFF stock_detail 等） |
| `AsOfSlice` / `JobBundleLoader` | 跨模块协作面（tag / BE 数据装载） |
| `ATTRIBUTION_*_FILE` / `ATTRIBUTION_EXAMPLE_PATH` | 归因落盘文件名与模板路径 |
| （进度落盘） | 跨模块用 `infra.progress.Progress.channel`；strategy 内部 `ProgressRecorder` 不经 contracts |
| `SimulateKind` / `WorkbenchStep` | 公开枚举 |

### latest_completed_trading_date

`Strategy.latest_completed_trading_date() -> str`

- **状态：** `beta`
- **描述：** 系统最新已收盘交易日（calculation 默认 end 等）
