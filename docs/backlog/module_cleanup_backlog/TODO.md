# Module cleanup backlog — 未完成

**来源：** `feature/clean-code` 审查遗留  
**约定：** 只记未做完 / 有意推迟；做完删行。有架构含义时补对应 `docs/DECISIONS.md`。  
**版本：** 当前分支每模块 `module_info.version` 最多 bump 一次；已 bump 的只对齐文头，勿再升号。

| 优先级 | 含义 |
|--------|------|
| P2 | 结构 / 文档 / 命名，择机 |
| P3 | 可选文档、低 ROI |

**2026-12-15 strategy 一轮停在这里。** 生产代码净行数没有下降。同名类不是可删的重复。下面这些不要再按「能省几千行」排期。

- strategy：三套报告指标、五引擎骨架、全模块 `PriceBar`、声明式序列化、五个 `Goal` 子类。枚举性能长叙述留在调试 / `performance_detail=full`。
- 七份用户扩展 `ops`：只抽了 `Utils.source`（语法、目录名、settings 文本）。不要收成一个 `ExtensionOps`。
- tag 的 `SliceTaskState` 不抽进 backtest_engine。ready date 已经走 `AsOfSlice`。
- data_source：helper 是实现，service 是入口。不要合成一个类，也不要为减行数拆 Manager / `BaseHandler`。
- setup 的 `init_userspace/assets`、backtest_engine 的 `__performance__/` 是种子和压测，不要当产品逻辑删。
- agent：本轮不评、不改。不要按 ToolSpec / `worker_loop` 对象化去估 1,500 行。`evaluate/` 是评测题，可挪出 `core/`，不要删。

---

## P2

### pytest · importlib 模式下 `core.modules.strategy.core` 模块对象被替换

- `--import-mode=importlib`：当 `core/modules/strategy/core/helpers/__test__`（或同级轻目录）先被收集时，pytest 按 spec 重建 `core.modules.strategy.core` 模块对象，`services` 父属性丢失（sys.modules 里仍在）；长字符串 `monkeypatch.setattr("core.modules.strategy.core.services...")` 目标解析会炸。
- 已把 `test_sample_list_resolver` 的两处字符串目标改成模块对象引用（受害方修复）。
- 根治方向：`core/strategy/core/__init__` 的 `from . import strategy` 减重，或规避 importlib 模式；在根治前，跨包 patch 一律用模块对象引用，勿用穿包长字符串。

### ui · import 进度轮询

- setup/settings 与 Watch 对 import 进度各有 800ms 轮询 → 抽一个共享 hook。

### bff · `stock_detail.py` 体积

- ~1.2k 行（K 线 / markers / chart layers 同文件）→ 拆 chart/layers 助手。

### strategy · HTTP/JSON 仍写 `strategy_name`

- 模块参数已收成 `strategy_key`。BFF 路径段和响应 JSON 的 `strategy_name` 与界面一起改。

### strategy · 门面膨胀（空转代理）

- `core/strategy.py` 后半是一行转发：`load_*_ui`、workbench、进度、包导入导出 → 移出 `Strategy`。留下 `simulate` / `_resolve_steps` / `_run_steps` / `scan_run`。
- BFF `StrategyRunnerImplementer` 里纯 `return Strategy.xxx` 的方法一并收掉。
- 成交、仓位、费用留在 `engines/`（fill matcher、allocation、price replay、portfolio）。勿搬进门面。

### series_relation / strategy · 展示层兜底

- presenter / `discovered_strategy` 等仍有磁盘/展示兜底；`strategy_sim` 注入空 `data_key`/`field` → 确认 UI 只读 `source`+`strategy_key` 后删 shim。

### backtest_engine

- `EntityExecutorDuckDB` / `SliceExecutorDuckDB` 只转发 `execute_with_duckdb_process_pool_scope` → 收成调用点的 scope 函数。
- `EntityBased.run` / `SliceBased.run` 与 `run(mode=)` 三套同签名 → 留一个公开入口。

### modules.indicator

- 路由三份知识（frozenset / if / 便捷方法）与 `AVAILABLE_INDICATORS` 漂移；`ALIAS_KEY` 上 contracts。

### modules.post_process

- DEC-05 presenter / ntq_email 特判；validator 与 topo 环检测重复；Facade `user_ops` 重复懒导入样板。

### modules.tag

- `find()` 仍返回内部 `DiscoveredTagInfo`；BFF 测试深导入 visualization；global/non_ts pipeline 相似。

### data_source · Drupal crawl_handlers.zip

- 在 repo 建可编辑 crawl 源树 + zip/sha256 流水线（现 SSOT 仍是 Drupal 二进制 zip）。
- Deploy 清孤儿 handler；mapping 补 `weight`；`stock_st_periods/helper` 深导入 `st_period_rules`；zip ↔ core 版本钉合。

### modules.data_contract

- 拆分 `contract_issuer.py`；catalog 双 API 合并；`UserContractOps` 常量对齐枚举。

### analysis

- `compare_run_summaries` 绑死归因 summary → 上 contracts 或迁回 strategy。
- XGB SHAP 摘要重复。

### modules.agent · 结构化协议线

- **reply_detect 检测器退役（有意推迟）：** `is_test_plan_confirm` / `is_portfolio_plan_confirm` / `is_tag_plan_confirm` / `asks_user_permission` / `is_deferred_plan_reply` / `is_next_step_offer` 已降级为「模型未给 plan/action 时的过渡兜底」；待 `lab/chains.jsonl` 加 `plan_unstructured` 采纳率计数跑 1–2 周后删正则、只留 schema 校验。
- **run.\* 管线：** write 槽收成 `{"action":"write_files","strategy_py":…,"settings_py":…}`；mid-bubble 转移（validate→start）自动化；完成后删 `execute_now` / `read_report_now` / `probe_stall` / `no_permission` nudge。
- **worker `tried_fps` 并入 DEC-15 `visit_counts`**（键已兼容 `tool:<name>#<args_fp>`）；tried board 从散文注入改 short 结构化投影。
- **`work_lanes._KIND_RULES_*` / `nav/patterns` 口令正则退役：** kind 只信 `task.kind` + 显式决策点。
- create-exists 三处判定（worker 本地闸 / 工具层幂等 / `_strategy_exists` 变量）收敛到 `strategy_presence` 单源。

### strategy / 亚日

- bar 标签约定：段起点还是段末，开任意 `Nm` 前写进 DECISIONS。
- 暴露通用 `bar_interval`，供 Agent / UI 选最小 timeframe。
- 亚日 `load_batch` 的 SQL `IN`。

---

## P3

### userspace · 既有外置根缺官方 modules

- 升级前已有的 userspace 若无 `ntq_external` → 软降级。升级或启动时从 zip 种入官方 modules。

### module_manager

- 缺 `module_title` 时面板仍回落中文 `display_title`。

---

## 相关

- [`CORE_MODULE_STANDARDS.md`](../../../CORE_MODULE_STANDARDS.md)、[`CODE_STYLE.md`](../../../CODE_STYLE.md) §13

## Agent 知识/nav 线遗留（2026-12-11 评审）

| 优先级 | 项 | 说明 |
|--------|------|------|
| P1 | 工具证据类结果保留更长 | `WORKING_KEEP_TOOL_PAIRS=2` + 3500 字硬顶会把多步 work 中第 3 步前的检索/读文件结果压成「只留工具名」，模型可能重复劳动。建议对证据类（search/read/read_report）保留更长，只压写类结果。评审四-6 |
| P1 | worker 写操作失败幂等性端到端用例 | 工具第一次返回失败 → 断言不重复写、task 状态停在可恢复点。评审三「未验证」项；这是「用户以为做完了但其实没做」唯一的提前拦截点。不要靠读代码，补 e2e |
| P2 | A/B 选卡回放进 CI | `--select` 需真 provider；可做成录播式（录制 provider 应答回放），让选卡质量回归可自动跑。评审四-4 |
