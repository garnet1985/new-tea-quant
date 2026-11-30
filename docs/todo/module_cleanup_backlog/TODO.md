# Module cleanup backlog — 模块审查遗留清单

**来源：** `feature/clean-code` 上对 `core/infra` / `core/modules`（及部分 `bff`/`tables`）的系统 review  
**约定：** 本清单只记**当时未做完 / 有意推迟**的债；已落地的清理不写。  
**版本规则：** 当前分支上每个模块 `module_info.version` **只允许 bump 一次**；后续在本分支再改代码时勿再升版本号。

---

## 怎么用

| 优先级（建议） | 含义 |
|----------------|------|
| P0 | 行为/互斥错误或安全缺口，应尽快 |
| P1 | 边界/穿透，影响可维护性 |
| P2 | 结构/文档/命名统一，可择机 |
| P3 | 可选文档、低 ROI |

改完一项就在本文件删行，并在对应模块 `docs/DECISIONS.md` 补一句若有架构含义。

---

## P0 — 行为 / 互斥

（空）

---

## P1 — 边界 / 穿透

### ui · `fed/build` / import 进度轮询

- **仍可查：** `fed/build` 仍入仓；setup/settings 与 Watch 对 import 进度各有 800ms 轮询。
- **状态：** [ ]

### infra.project_context · 多处深导入 `PathManager`

- **现象：** 测试 / 少数模块仍直连 `PathManager` 做 mock（生产 setup 三处已改 Facade）。
- **方向：** 测试 fixture 优先 mock `ProjectContext.path` / `cache`。
- **备注：** membership 单测已 mock Facade；`DATA_PACKAGE_KINDS` 已上 contracts（DEC-07）。
- **状态：** [ ] 测试侧逐步收敛

### modules.strategy · 大量 `strategy.core.*` 穿透

- **现象：** BFF / agent / series_relation 等约百级 deep-import（`ArtifactStore`、consts 等）。
- **方向：** 收窄 `contracts` 或 Facade 加载助手；不做引擎重写级别一次到位。
- **状态：** [ ]

### modules.cli · setup.core 深导入（维护者脚本）

- **已修：** `be_perf` → `BacktestEngine.Bench`（sys.path 仅在 BE `perf_bench` 内）。
- **仍可查：** dev 脚本对 setup.core 的维护者路径。
- **状态：** [ ]

### data_manager · 表名 SSOT / god services / 边界

- **P2 余项：** 扩表名枚举或与 `core/tables` 校验；拆 kline/tag/list。
- **状态：** [ ]

---

## P2 — 结构 / 命名 / 门面位置

### bff · `stock_detail.py` 体积

- **现象：** ~1.2k 行（K 线 / markers / chart layers 同文件）；生产路径已不 deep-import `strategy.core`。
- **方向：** 择机拆 chart/layers 助手。
- **状态：** [ ]

### Facade 文件不在模块根（CORE 指标）

下列大模块 Facade 仍在 `core/<name>.py`，与「根目录 `<module>.py`」不完全一致（有的已文档说明）：

| 模块 | 现状 |
|------|------|
| strategy | `core/strategy.py` |
| tag | `core/tag.py` |
| data_source | `core/data_source_manager.py`（另有根 `data_source.py`） |
| backtest_engine | 对照已较规范；perf 脚本仍深导入 `Timeline` |

- **方向：** 择机挪到根或正式在 DECISIONS 写「允许 core/ 门面」。
- **状态：** [ ]

### strategy · `strategy_name` vs `strategy_key` 双轨

- **现象：** 门面/BFF/URL 多用 `strategy_name`；进度/sim/部分 API 用 `strategy_key`（值常相同）。
- **方向：** 对外收敛命名；wire 层可保留 alias 文档。
- **状态：** [ ]

### series_relation / strategy · 展示层兜底

- **现象：** presenter / `discovered_strategy` display_name 等仍有 flat 摘要等磁盘/展示兜底（非公开 API shim）；series_relation `strategy_sim` 仍注入空 `data_key`/`field` 供展示。
- **方向：** 确认 UI/报告只读 `source`+`strategy_key` 后删 shim；strategy deep-import artifact 收口 Facade。
- **状态：** [ ]

### backtest_engine

- 缺可选 `docs/CONCEPTS.md`。
- `BacktestEngine.Performance` 与 `core/performance` 双入口（仅内部；可收紧 `__all__`）。
- entity/slice `execute_pipeline` 结构并行 — 勿过早抽公共层。
- `__performance__/run.py` 仍深导入 strategy（bench 可接受）。
- **状态：** [ ]

### data_source

- `DataSourceConfigError` / `RESERVED_DEPENDENCY_KEYS` 未进 contracts（userspace 要 catch / 文档指深路径时再加）。
- `docs/BUFFER_PIPELINE.md` 可迁 `docs/notes/`。
- `freshness_probe` 懒导入 `ntq_external.member_profile`（demo UI）— 可选 Port。
- **状态：** [ ]

### modules.indicator

- **P2：** 指标路由三份知识（frozenset / if 链 / 便捷方法）与 AVAILABLE_INDICATORS 漂移风险；`ALIAS_KEY` 等可上 contracts；`warmup`/`get_indicator_help` 无生产调用方。
- **状态：** [ ]

### modules.market_profile

- **P2：** userspace `merge_market_profile_dicts` 未接入本模块（见 general_market_support）；`settings["key"]` vs `profile_id`；`is_within_price_limit*` 生产少用。
- **状态：** [ ]

### modules.post_process

- **P2：** DEC-05 presenter / ntq_email 特判；validator 与 topo 环检测重复；Facade user_ops 重复懒导入样板。
- **状态：** [ ]

### modules.tag

- **P2：** `find()` 仍返回内部 `DiscoveredTagInfo`；BFF 测试深导入 visualization；global/non_ts pipeline 相似。
- **状态：** [ ]

### data_source · Drupal crawl_handlers.zip（中转站包）

- **P1/P2：** 在 repo 建可编辑 crawl 源树 + 打 zip/sha256 流水线（现 SSOT 仍是 Drupal 二进制 zip）。
- **P2：** Deploy 可选清理 zip 未列出的孤儿 handler 目录；crawl mapping 补 `weight`；`stock_st_periods/helper` 深导入 `core.tables…st_period_rules`；zip ↔ core 版本钉合。
- **状态：** [ ]

### tables

- 无 Facade/`contracts`（按发现设计可接受）；缺可选 QUICKSTART / DECISIONS / CONCEPTS。
- `module_info.dependencies` 空但运行依赖 `infra.db` / `utils`（可文档化或声明）。
- **P2：** adj_factor god model；macro model 八份相似。
- **状态：** [ ]

### modules.data_contract

- **P2：** 拆分 `contract_issuer.py`；catalog 双 API 合并；`UserContractOps` 常量对齐 ContractType/Scope；issuer 内 `"global"` 字面量改枚举。
- **状态：** [ ]

### ntq_external

- 无模块级 `contracts.py` / `QUICKSTART`（可选）。
- 调用方仍穿透 `ai/member_channel`、`member_profile` 等子模块。
- `member_profile` / `member_mail_quota` GET 管线相似可小合并；`ai/__init__` 过宽导出。
- **状态：** [ ]

### analysis

- **P1：** analyzer `attribute` 步接线 `Classical`/`ML` 原语（现生产几乎只用 `coerce_float`）
- **P1：** `contracts` 仍空；等 DEC-03…05 后再加结果类型
- **P2：** `compare_run_summaries` 绑死归因 summary schema → 上 contracts 或迁回 strategy
- **P2：** XGB classifier/regressor SHAP 摘要仍有重复
- **P3：** `summarize_column` 无生产调用方（可留可删）
- 归因 I/O 留在 strategy analyzer — **预期边界**
- **状态：** [ ]

### modules.agent

- `_strategy_key` / `_tag_key` 近重复；`tool_runner` 巨型静态 import map；`read_reports` 过大。
- 单测 `test_validate_meta_key` 深导入 strategy.core；`conf/__init__` 再导出桶可缩。
- `read_url` / `web_search` User-Agent 版本字面量与 module 版本漂移。
- **状态：** [ ]

### membership / export_import

- 已较干净；无强制后续。export_import zip-slip 已修。

### machine_capacity · Windows `get_disk_type` 不按 path

- **现象：** Win 用全机 `PhysicalDisk.MediaType`，忽略 `path`（DEC-03）。
- **方向：** 若产品要按数据目录精确选盘，再补卷→磁盘映射。
- **状态：** [ ]

---

## P3 — 文档 / 元数据

### 全仓文档版本漂移（publish 检查）

- **现象：** `publish_prep` 的 `test_module_docs_match_module_info_version` 曾报多模块头不一致（ntq_external / setup / updater / utils 等）。
- **方向：** 与 `module_info` 对齐一轮（注意：本分支已 bump 过的模块**不要再升号**，只对齐文头）。
- **状态：** [ ]

### updater

- 未正式启用；编排 / migrate CLI 可能重做。本轮仅轻触文档（DEC-02）。
- **方向：** 重设计时再清 `core/orchestrator` 等。
- **状态：** [ ] 待产品排期

---

## 已在本轮处理、勿重复开单（备忘）

| 项 | 结果 |
|----|------|
| infra.ai ↔ ntq_external 反向依赖 | `complete_http` + `member_channel.complete` |
| db 包根再导出 / `ensure_data_manager_restored` | 仅 `Db` + contracts |
| cmd_layout separator / icon 别名 | 已删 |
| discovery API 漏记 `parse_yaml_text` / `load_python_namespace` | 已补 |
| export_import zip-slip | 已校验 |
| job_pipeline → setup 硬依赖 | 改为 `set_import_progress_reader` |
| job_pipeline `strategy_scan` 误猜 `pipeline-*` 根 | DEC-10 → `scan-*` |
| progress 测试深导入 `core.store` | `Progress.reset_for_tests` |
| project_context setup 三处 PathManager 生产深导入 | 改 Facade / contracts |
| membership token 文件名双写 | contracts.MEMBERSHIP_TOKEN_FILE_NAME |
| setup 单测 PathManager 深 mock | `NTQ_USERSPACE_ROOT` + ProjectContext |
| setup → ntq_external 硬依赖 | PackageFetcher 注入（DEC-06） |
| Trace.register_endpoint + BFF create_app drain | 已修 |
| Utils.net 门面；urlopen 深导入 | 已迁 Utils.net |
| CLI renew 深导入 data_source.run_status | 已走 Facade |
| project_context `get_ai_*` | 已删 |
| series_relation `strategy`↔`strategy_key` 兼容 | 已删 |
| install_demo / install_member HTTP 双份 | `ntq_external.install_http` 共用 |
| progress safe-id / deepest 多处复制 | `Progress.tree`（DEC-06） |
| job_pipeline `_atomic_write` 双份透传 | 直调 `store_io.atomic_write_json` |
| setup 体积文案 / db JSON 读 | `size_format` + `load_json_dict` |
| 多处原子 JSON/字节写盘 | `Utils.io.atomic_write_*`（progress / pipeline / install_http） |
| BFF strategy_scan → JobPipeline | DEC-08 |
| BFF Setup.runtime / license 门面 | setup DEC-04 |
| process_cleanup → Utils.process；UI 端口 → ui.json | setup/cli 不再依赖 ui |
| BFF TempCleanup → Cli.dev | cli ARCHITECTURE 对齐 |
| strategy settings catalogs / timeline / rolling | contracts + Facade |
| setup → data_manager 硬依赖 | DataSessionProvider 注入（setup DEC-07） |
| project_context core_info → core.system | 改读 system.json（DEC-08） |
| job_pipeline 测试穿透 queue_store | use_runtime_dir_for_tests + USERSPACE_ROOT（DEC-11） |
| BFF WorkbenchSnapshots 继承 core | 改组合 Strategy 门面 + hydrate |
| BFF 归因报告 deep-import persist | load_attribution_report + contracts 文件名 |
| BFF decision OverallReport 穿透 | 改 Strategy.load_overall_report_ui |
| BFF stock_detail strategy.core 类型 | contracts + load_entity_list_ui |
| CLI be_perf sys.path 进 __performance__ | BacktestEngine.Bench |

---

## 相关链接

- 准则：[`CORE_MODULE_STANDARDS.md`](../../../CORE_MODULE_STANDARDS.md)、[`CODE_STYLE.md`](../../../CODE_STYLE.md) §13、[`docs/module-doc-standard.md`](../../module-doc-standard.md)
- 市场相关另册：[`../general_market_support/TODO.md`](../general_market_support/TODO.md)
