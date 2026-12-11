# Module cleanup backlog — 未完成

**来源：** `feature/clean-code` 审查遗留  
**约定：** 只记未做完 / 有意推迟；做完删行。有架构含义时补对应 `docs/DECISIONS.md`。  
**版本：** 当前分支每模块 `module_info.version` 最多 bump 一次；已 bump 的只对齐文头，勿再升号。

| 优先级 | 含义 |
|--------|------|
| P2 | 结构 / 文档 / 命名，择机 |
| P3 | 可选文档、低 ROI |

（P0 / P1 已空。Quick win：文档头对齐、BUFFER_PIPELINE→notes、DS contracts 导出、issuer 枚举、删 warmup/help/summarize_column Facade、BE performance `__all__` 清空、tables dependencies 已声明。）

---

## P2

### conf / constants 续抽（本轮已做必要项）

- setup / updater / agent / backtest_engine / data_contract 深层字面量与大块 tunables  
- ARCHITECTURE 仍写旧 `*_constants.py` / `const/` 包名 → 择机改文档  
- userspace conf override 等 Module Manager；locale / FED 壳文案等协议  

### ui · `fed/build` / import 进度轮询

- `fed/build` 仍入仓（产品/CI 另议）；setup/settings 与 Watch 对 import 进度各有 800ms 轮询 → 择机抽共享 hook。

### data_manager · god services / 余下字面量表名

- kline/tag/list 服务体量大；部分 `sys_*` 字面量未改 `BaseTableNames` → 择机拆服务 + 字面量收敛。

### bff · `stock_detail.py` 体积

- ~1.2k 行（K 线 / markers / chart layers 同文件）→ 择机拆 chart/layers 助手。

### Facade 不在模块根

| 模块 | 现状 |
|------|------|
| strategy | `core/strategy.py` |
| tag | `core/tag.py` |
| data_source | `core/data_source_manager.py`（另有根 `data_source.py`） |

- 择机挪到根，或 DECISIONS 写明「允许 `core/` 门面」。

### strategy · `strategy_name` vs `strategy_key` 双轨

- 门面/BFF/URL 多用 `strategy_name`；进度/sim 部分用 `strategy_key` → 对外收敛命名。

### strategy · 门面膨胀（空转代理）

- `core/strategy.py` 后半是一行转发：`load_*_ui`、workbench、进度、包导入导出 → 择机移出 `Strategy`。留下 `simulate` / `_resolve_steps` / `_run_steps` / `scan_run`。
- BFF `StrategyRunnerImplementer` 里纯 `return Strategy.xxx` 的方法一并收掉。
- 成交、仓位、费用留在 `engines/`（fill matcher、allocation、price replay、portfolio）。勿搬进门面。

### series_relation / strategy · 展示层兜底

- presenter / `discovered_strategy` 等仍有磁盘/展示兜底；`strategy_sim` 注入空 `data_key`/`field` → 确认 UI 只读 `source`+`strategy_key` 后删 shim。

### backtest_engine

- 缺可选 `docs/CONCEPTS.md`。  
- `__performance__/run.py` 深导入 strategy.core（bench 可接受，勿当产品路径）。  
- entity/slice `execute_pipeline` 并行 — 勿过早抽公共层。  
- `EntityExecutorDuckDB` / `SliceExecutorDuckDB` 只转发 `execute_with_duckdb_process_pool_scope` → 收成调用点的 scope 函数。  
- `EntityBased.run` / `SliceBased.run` 与 `run(mode=)` 三套同签名 → 留一个公开入口。  
- 填池循环、Timeline、SharedMemory 不动。

### data_source

- `freshness_probe` 懒导入 `ntq_external.member_profile` — 已软失败；可选再收成 Port（非阻塞）。

### modules.indicator

- 路由三份知识（frozenset / if / 便捷方法）与 `AVAILABLE_INDICATORS` 漂移风险；`ALIAS_KEY` 可上 contracts。

### modules.post_process

- DEC-05 presenter / ntq_email 特判；validator 与 topo 环检测重复；Facade `user_ops` 重复懒导入样板。

### modules.tag

- `find()` 仍返回内部 `DiscoveredTagInfo`；BFF 测试深导入 visualization；global/non_ts pipeline 相似。

### data_source · Drupal crawl_handlers.zip

- 在 repo 建可编辑 crawl 源树 + zip/sha256 流水线（现 SSOT 仍是 Drupal 二进制 zip）。  
- Deploy 可选清孤儿 handler；mapping 补 `weight`；`stock_st_periods/helper` 深导入 `st_period_rules`；zip ↔ core 版本钉合。

### tables

- 缺可选 QUICKSTART / DECISIONS / CONCEPTS。  
- adj_factor god model；macro model 八份相似。

### modules.data_contract

- 拆分 `contract_issuer.py`；catalog 双 API 合并；`UserContractOps` 常量对齐枚举。

### ntq_external

- 无模块级 `contracts.py` / `QUICKSTART`（可选）。  
- 调用方仍穿透 `ai/member_channel`、`member_profile`；GET 管线可小合并；`ai/__init__` 过宽导出。

### analysis

- analyzer `attribute` 步接线 `Classical`/`ML`（现几乎只用 `coerce_float`）。  
- `contracts` 仍空（等 DEC-03…05 后再加结果类型）。  
- `compare_run_summaries` 绑死归因 summary → 上 contracts 或迁回 strategy。  
- XGB SHAP 摘要重复。

### modules.agent · P0/P1 后续（stage + 结构化协议线）

- **reply_detect 检测器退役（有意推迟）：** `is_test_plan_confirm` / `is_portfolio_plan_confirm` / `is_tag_plan_confirm` / `asks_user_permission` / `is_deferred_plan_reply` / `is_next_step_offer` 已降级为「模型未给 plan/action 时的过渡兜底」；待 `lab/chains.jsonl` 加 `plan_unstructured` 采纳率计数跑 1–2 周后删正则、只留 schema 校验。  
- **run.\* 管线收归程序驱动（P2）：** ~~harness 按 `task.stage` 自发下一步工具调用~~ **P2-lite 已落地**（读报告 / 断点 start / 缺目录 create 三类幂等步由 harness 直接执行）；剩余：write 槽也收成结构化输出（`{"action":"write_files","strategy_py":…,"settings_py":…}`）、mid-bubble 转移（validate→start）同样自动化，完成后删 `execute_now` / `read_report_now` / `probe_stall` / `no_permission` nudge。  
- **worker `tried_fps` 并入 DEC-15 `visit_counts`**（键已兼容 `tool:<name>#<args_fp>`）；tried board 从散文注入改 short 结构化投影。  
- **`work_lanes._KIND_RULES_*` / `nav/patterns` 口令正则退役：** kind 只信 `task.kind` + 显式决策点。  
- create-exists 三处判定（worker 本地闸 / 工具层幂等 / `_strategy_exists` 变量）收敛到 `strategy_presence` 单源。

### machine_capacity · Windows `get_disk_type`

- Win 用全机 `PhysicalDisk.MediaType`，忽略 `path`（DEC-03）。产品要按数据目录选盘时再补卷→磁盘映射。

### market_rules · 长期扩展（专题已收口）

- forex / crypto / commodity stub；港股逐股手数等能力扩展  
- stratified 可选按 `stock.list` 行业等元数据字段分层（现仅 `sampling.strata` + `id_pattern`）  
- 调研底稿只读：[`../general_market_support/market_rules_research/`](../general_market_support/market_rules_research/)

### strategy / 亚日 · 框架抛光（非阻塞）

- bar 标签约定 DEC（段起点 vs 段末；开任意 `Nm` 前钉死）  
- Agent / UI 最小 timeframe 选择（暴露通用 `bar_interval`）  
- 用户可见限制说明：亚日 identity 复权、净值曲线仍按日 MTM  
- 亚日 `load_batch` SQL IN（表层性能）

---

## P3

### userspace · 既有外置根缺官方 modules

- `ntq_external` 已迁 `userspace/modules/`，随 `userspace.zip` 下发。外置 / 升级前已有的 userspace 若无该目录 → 软降级（gate / ImportError）。择机：升级或启动时从 zip 种入官方 modules。

### module_manager · 后置

- ~~catalog 扫描短 TTL 缓存（`set_enabled` 失效）~~（0.6.1 已做）
- 域 hooks 与 Manager 更深衔接（非全局总线；两套根可并存，见 EXTENSION_POINTS）
- modules 面板英文：缺 `module_title` 时仍回落中文 `display_title`
- 产品化：是否重新挂 `infra.ai` 设置槽（yaml 或 Python 贡献者；现刻意不挂）

### updater

- 自动升级主线（P0–P2）已落地；剩余推迟项见 [`../auto_upgrade/TODO.md`](../auto_upgrade/TODO.md)。
- 择机：Slow renew 子进程化、orchestrator 文档再瘦、cleanup review 按文件夹扫一遍。

### ntq_knowledge / 模块 USER_GUIDE 并入后精修

- 已将原 `know_how` 整段并入 `strategy` / `tag` / `post_process` / `indicator` 的 `USER_GUIDE.md`，wiki 改薄入口；**择机**删重复小节、统一口吻、拆过长 strategy USER_GUIDE 为模块内多文（仍禁止 wiki 双写）。
- agent `core/executor/`：**已删**（`shared`→`infra/llm`；`work_lanes`→`intents/work_lanes`；旧 worker/explain pipeline 已移除）。
- agent LLM worker 环：**已迁** `intents/work/worker_loop.py`；`strategy_author` / `tag_create` 确认后走 worker（不再只做 create/validate 骨架）。

---

## 相关

- [`CORE_MODULE_STANDARDS.md`](../../../CORE_MODULE_STANDARDS.md)、[`CODE_STYLE.md`](../../../CODE_STYLE.md) §13  
- 市场 / 原 market_profile（归档）：[`../general_market_support/TODO.md`](../general_market_support/TODO.md)  
- 契约另册：[`../circulating_data_contract/TODO.md`](../circulating_data_contract/TODO.md)

## Userspace 扩展内聚（跟进）

- [x] 产品 data_source → `userspace/modules/ntq_external`（data_source）（handlers + mapping + providers）
- [x] 序列关系场景 → `userspace/modules/ntq_series_relation`（引擎仍 core）
- [x] 删除 `userspace/extensions/`（无兼容）

## Agent 知识/nav 线遗留（2026-12-11 评审）

| 优先级 | 项 | 说明 |
|--------|------|------|
| P1 | 工具证据类结果保留更长 | `WORKING_KEEP_TOOL_PAIRS=2` + 3500 字硬顶会把多步 work 中第 3 步前的检索/读文件结果压成「只留工具名」，模型可能重复劳动。建议对证据类（search/read/read_report）保留更长，只压写类结果。评审四-6 |
| P1 | worker 写操作失败幂等性端到端用例 | 工具第一次返回失败 → 断言不重复写、task 状态停在可恢复点。评审三「未验证」项；这是「用户以为做完了但其实没做」唯一的提前拦截点。不要靠读代码，补 e2e |
| P2 | A/B 选卡回放进 CI | `--select` 需真 provider；可做成录播式（录制 provider 应答回放），让选卡质量回归可自动跑。评审四-4 |
| P2 | catalog 提取字段名列 | `stock_list_filter` 类精确标识符靠 aliases 显式声明；可从 aliases 自动提取带下划线的项进目录。评审二-8（E05 现 R@3 已过，收益边际） |
| P3 | 词典缺口：回撤/K线词条本体 | 排查路径已通（data_infrastructure 新节），报告/组合文档缺「回撤」词条本身；可由 AI 批量补 |
