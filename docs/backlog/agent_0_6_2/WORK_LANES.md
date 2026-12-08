# Agent work 二次分流（lanes）

**状态：** **已收口**（2026-12-08）。Nav 仍出大门类 `work`；细分用 Task.kind / lane，不拆 Nav。  
**相关：** [INDEX.md](./INDEX.md) · [NAVIGATOR_INTENTS.md](./NAVIGATOR_INTENTS.md) · [FIXED_ACTIONS.md](./FIXED_ACTIONS.md) · Custom 内容契约 [`../user_extensibility/CUSTOM_MODULE_CONTENT.md`](../user_extensibility/CUSTOM_MODULE_CONTENT.md)

---

## 原则

- Navigator 对外保留 **`work`**；二次分流挂在 work 内（`lane` + Task.kind）。
- **作用域**决定写哪里：运算资产 vs custom 模块 vs 全局配置，三者不要混。
- **有行为差才加 kind**；工具白名单按 kind 收，避免 work 一把梭全开。

---

## 必须有交代的场景（产品 ↔ agent）

| 场景 | 固定交代 | 主要靠 |
|------|----------|--------|
| 抽象概念现有数据表达不了 | 查库存 → 说清缺口 → **handoff** 到 tag / data_ext（或降期望） | `handoff_work` + 专科 lane |
| 用户要用自己的数据（含 CSV） | **handoff → data_ext**；策略只引 data_key；无一键灌 CSV | data_ext；演示见 `ntq_demo` |
| 只要一部分股票的回测 | **默认随机 ~300**；计划必写「股票样本」；全市场须用户明示 | strategy `author` + prompt |
| 扫不了 | `check_scan_readiness` / `start_scan` 失败带回 `next_action` → 白话解释 | `ops.scan` |
| 为扫对要不要先更新数据 | 门禁驱动；确认后 renew，再扫；不擅自全量 | `ops.scan`（含 renew 白名单） |

决策者模式：不进 agent。单股解读：`read_strategy_entity_report`（strategy 公共只读）。

### 跨 lane handoff（约定）

- **原则：** tag / data_contract / data_source /（专用）data_ops 有各自 work kind；strategy **转交**而非在本 lane 硬做。
- **工具：** `handoff_work` → 专科白名单；`complete_work_handoff` → 接回 `binding.resume_kind`。
- **同轮换闸：** 工具返回 `work_gate_switched` 后 worker **立刻**刷新 system 工具表与执行白名单，无需用户再说「继续」。
- **状态：** 转交中 `ensure_worker_task` / gate 钉住当前专科 kind，避免换措辞丢接回点。

---

## Lanes

| Lane | 做什么 | 写/改哪里 | 不是 |
|------|--------|-----------|------|
| `strategy` | 建改跑策略、settings、扫描、归因、滚动 | `userspace/strategies/` | custom 模块包 |
| `tag` | 建改跑标签 | `userspace/tags/`（运算资产） | custom 模块包 |
| `data_ops` | renew、预览、只读数据面操作 | 运行时 / 库；一般不新建扩展包 | 建表/建契约 |
| `data_ext` | 建表 / 源 / 契约 / 后处理 adapter·编排 | **某个启用的 custom 模块**子树（见 CUSTOM_MODULE_CONTENT） | strategy/tag；无扁平 `extensions/` |
| `config_ops` | data.json、markets 覆盖、database 等 | `userspace/system/config/` | 塞进模块包 |

**`data_ext` 作用域 = custom 模块。** 关模块后该包贡献退出发现。

**另案：** 序列关系场景已在 `ntq_series_relation`；引擎仍 core。整包迁 custom / agent lane 另开。custom 内挂 agent tools — 本期不做。

---

## 与工具的关系（摘要）

- 已接「动手」工具 ≈ strategy / tag / data_ext（表·源·契约·后处理）/ data_ops（renew·预览）。
- 脚手架与 agent 写路径：`data_ext` 必须带 **目标 `module`**（custom 模块名）。

---

## Lane：`strategy`（本版先钉）

**作用域：** 只动 `userspace/strategies/<key>/`（及该策略跑批产物）。不写 modules / tags / system config。

**与 explain 切开：** 只聊思路、本轮不写码 → Nav `explain`（旧名 strategy_ideas）。要落成目录 / 改码 / 开跑批 → `work` + `lane=strategy`。

### 用户目的 → kind

| 用户目的 | kind | 说明 |
|----------|------|------|
| 笼统想法 → 可跑算法 | `ideate` | 入口态：收数据/wiki → 草案 → **plan_confirm**；确认前不写盘、不开跑 |
| 新建 / 改写代码或 settings | `author` | create / write / validate |
| 机会盘点 | `run.enumerate` | |
| 信号有没有用 | `run.price_factor` | |
| 模拟投资（资金层） | `run.portfolio` | |
| 三层串联 simulate | `run.simulate` | 与单层 portfolio 不同 |
| ~~决策模拟 decision~~ | — | **不进 agent**（人机 REPL，CLI/UI：`sd`/`sdl`/`sdd`） |
| 归因 | `analyze.attribute` | 须已有对应层主 version |
| 滚动对照 | `analyze.rolling` | 可含改 `rolling.py` |
| 扫描当下机会 | `ops.scan` | |
| 排查错误 | `investigate` | validate 失败 / 报告异常 → 修 → 再跑 |
| 读报告 / 列策略 | （横切） | 各 kind 收尾或只读；不单开大门类 |

**隐形能力 = `ideate`：** 不是第九种跑批，而是 author/run 之前的构思+确认管道。

### 计划方式：只保留 general

- **唯一模式：** 自由对话收目标 → 模型出 plan → **`plan_confirm`** → 动手（即现在的 general）。
- **不做** detail / 固定问卷多模式，也不先问用户「选哪种计划方式」（避免多一级问询）。
- 展示上可以把 confirm **画成多步**（摘要 / 即将写盘 / 即将开跑），但那是 **UI 呈现**，不是第二套收集流程；背后仍可一轮交互定稿。
- 槽位不够时：在同一条 general 对话里追问缺项，不切换「引导模式」品牌。

### 工具白名单（按 kind）

公共只读（各 kind 可用）：报告类 + `read_progress` + `read_strategy_entity_report`；探查：`list_indicators`、`list_stock_pool_dimensions`、`trading_calendar`、`check_data_freshness`、`list_data_contract_keys`、`describe_data_contract`、`list_tag_summaries`、`check_scan_readiness`；通用 `list_dir` / `read_file` / `search_files`。

| kind | 可调用（动手） | 默认顺序 |
|------|----------------|----------|
| `ideate` | **无写盘工具**；最多只读策略/报告/探查类 | 草案 → plan_confirm → 转 `author` 或 `run.*` |
| `author` | `create_strategy`、`write_strategy_files`、`validate_strategy`、`set_strategy_enabled`；（归因参数）可写 `attribution_py` | create? → write → validate；通过后再开 run |
| `run.enumerate` | `validate_strategy`（若未验）、`start_enumerate` | validate? → start → progress → read |
| `run.price_factor` | 同上 + `start_price_factor` | |
| `run.portfolio` | 同上 + `start_portfolio` | |
| `run.simulate` | 同上 + `start_simulate` | |
| ~~`run.decision`~~ | **不做**（CLI/UI） | |
| `analyze.attribute` | `write_strategy_files`（仅 attribution）、`start_attribute_{enumerate,price,portfolio}` | 有主 version → start → read_attribution |
| `analyze.rolling` | `write_strategy_rolling`、`validate_strategy_rolling`、`start_rolling` | write? → validate → start → read_rolling |
| `ops.scan` | `validate_strategy`、`check_scan_readiness`、`check_data_freshness`、`start_data_renew`、`read_renew_progress`、`list_data_sources`、`start_scan` | 就绪？→（确认后 renew？）→ start → read_scan |
| `investigate` | `author` 白名单 ∪ 相关 `run.*` / `analyze.*` / scan 链（按失败点收窄） | 读错因 → 最小修补 → validate → 再跑失败的那一层 |

未列工具默认 **不开**（含 data_ext 写工具 / tag 写工具），除非用户话术已切 lane。`ops.scan` 例外：允许门禁驱动的 renew。

### plan_confirm 强度

| 场景 | 确认 |
|------|------|
| `ideate` → 首次落地（新建 key 或大改 `strategy.py`） | **必须** plan_confirm（计划含：key、信号要点、拟跑哪一层） |
| `author`：改 `strategy.py` / 关键 settings（标的池、区间、仓位规则） | **必须**（短确认即可） |
| `author`：只改 `attribution.py` / 非关键展示字段 | 可轻确认或跳过 |
| 已有 key、已 validate：再跑 `enumerate` / `price_factor` / `portfolio` / `simulate` / `scan` / 归因 / 滚动 | **默认直接执行**；用户显式「先别跑」则停 |
| `analyze.rolling` 且要改 `rolling.py` 窗口 | 改文件前短确认 |
| `investigate` 要改码 | 同 `author` 改码规则 |

Worker 侧已有 `plan_confirm` / `blocked_confirm`（见 FIXED_ACTIONS）；与 Nav `confirm`（暂缓）不是同一层。

### 行为 pattern（挂接）

- 入口构思：`plan_confirm` →（同意）`author` 或 `run.*`
- 跑批中：进度用 `read_progress`；**完成前禁止编造结果数字**
- 收尾：`work_present`（套 backtest_enum / price / portfolio / 归因 / 扫描模版）

### 实现状态

| 项 | 状态 |
|----|------|
| 工具面（上表白名单） | **已有**；decision **刻意不做** |
| Nav → `work` | **已有** |
| Task.`lane` + kind 分流 / 白名单闸 | **已收口**（`work_lanes.py` → dispatch → worker） |
| ideate → plan_confirm（general） | **已收口** |
| 探查 / enable / scan·renew / 五场景 / entity | **已收口** |
| 跨 lane handoff | **已收口**（含同轮换闸） |

---

## 计划方式（各 lane 共用）

各 lane **只 general**：自由对话 → plan → `plan_confirm`（按强度表）→ 动手。不做 detail 问卷；不先问用户选模式。confirm 可多步 **展示**。

---

## Lane：`tag`

**作用域：** `userspace/tags/<key>/`。不写 strategies / modules / system config。  
策略侧要用标签：strategy **handoff → tag**，算完再接回（不在 strategy 里硬写标签）。

### 用户目的 → kind

| 用户目的 | kind | 说明 |
|----------|------|------|
| 笼统想法 → 打标规则 | `ideate` | 草案 → plan_confirm；确认前不写盘 |
| 新建 / 改 tag.py·settings | `author` | create / write / validate / set_enabled |
| 跑打标 | `run` | start_tag |
| 排查错误 | `investigate` | validate 失败 → 修 → 再跑 |
| 读报告 / 列表 | （横切） | list/read |

### 工具白名单

公共只读：`list_tag_summaries`、`read_tag_report`、`read_progress`；写作探查（indicators / 契约 key / 股票池维度 / calendar / freshness）；`list_dir` / `read_file` / `search_files`；lookup / wiki 类。

| kind | 动手工具 |
|------|----------|
| `ideate` | 仅公共只读 |
| `author` | `create_tag`、`write_tag_files`、`validate_tag`、`set_tag_enabled` |
| `run` | `validate_tag`（若未验）、`start_tag` |
| `investigate` | author ∪ run |

### plan_confirm

| 场景 | 确认 |
|------|------|
| ideate / 新建 / 大改 `tag.py` | **必须** |
| 已有 key 再 `start_tag` | 默认直接执行 |

---

## Lane：`data_ops`

**作用域：** 运行时库 / renew；**不**新建表·契约·源（那是 `data_ext`）。

### 用户目的 → kind

| 用户目的 | kind | 说明 |
|----------|------|------|
| 续传 / 增量更新 | `renew` | start_data_renew |
| 看进度 | `progress` | read_renew_progress |
| 预览 / 查表结构 / 新鲜度 | `inspect` | list/describe/preview/freshness/indicators/dimensions/calendar |
| 排查 renew 失败 | `investigate` | inspect ∪ renew |

### 工具白名单

| kind | 工具 |
|------|------|
| `renew` | `start_data_renew`、`read_renew_progress`、`check_data_freshness`、`list_data_sources`；公共 list/read |
| `progress` | `read_renew_progress`、`check_data_freshness` |
| `inspect` | 上表 + `describe_data_contract`；`check_data_freshness` 含 `sources_needing_renew` |
| `investigate` | renew ∪ inspect |

### plan_confirm

| 场景 | 确认 |
|------|------|
| `start_data_renew`（尤其全量 / 多源） | **短确认**（范围、源） |
| 只读 inspect | 不需 |

---

## Lane：`data_ext`

**作用域：** 某启用 **custom 模块** 的 `tables` / `data_contract` / `data_source` / `post_process/**`。写路径必须带 **`module`**。

### 用户目的 → kind

| 用户目的 | kind | 说明 |
|----------|------|------|
| 建/改表 | `table` | create/write/validate/ensure_physical |
| 建/改数据源 | `data_source` | create/write/register/validate |
| 建/改契约 | `data_contract` | create/write/register/validate/describe |
| 后处理 adapter | `pp_adapter` | create/write/validate/list/describe |
| 后处理编排 | `pp_processor` | create/write/validate/list/describe/set_enabled |
| 序列关系 | `series_relation` | list/describe/create/write/validate/run（挂本 lane；引擎仍 core） |
| 排查 | `investigate` | 按失败点并集收窄 |

策略要扩数据面：handoff → 本 lane，**不要**在 strategy 写盘。CSV：脚手架 + 用户放文件；无一键灌库。空 kind 只开公共只读（不开全部写工具）。

### 工具白名单（按 kind 并公共只读 list/describe）

| kind | 动手 |
|------|------|
| `table` | `create_table`、`write_table_files`、`validate_table`、`ensure_physical_table` |
| `data_source` | `create_data_source`、`write_data_source_files`、`register_data_source`、`validate_data_source` |
| `data_contract` | `create_data_contract`、`write_data_contract_files`、`register_data_contract_key`、`validate_data_contract`、`describe_data_contract` |
| `pp_adapter` | `create_post_process_adapter`、`write_post_process_adapter_files`、`validate_post_process_adapter`、`list_*`、`describe_*` |
| `pp_processor` | `create_post_process_processor`、`write_post_process_processor`、`validate_post_process_processor`、`set_post_processor_enabled`、`set_post_process_run_enabled`、`get_post_process_run_enabled`、list/describe |
| `series_relation` | `list/describe/create/write/validate/run_series_relation` |
| `investigate` | 上表并集（可再按报错收窄） |

### plan_confirm

| 场景 | 确认 |
|------|------|
| 新建表/源/契约/adapter/processor | **必须**（含目标 `module`） |
| 改已有文件 | 短确认 |
| 只 list/describe | 不需 |

---

## Lane：`config_ops`

**作用域意图：** `userspace/system/config/`（data.json、markets、database、worker 等）。

### 现状（诚实）

Agent **读不了** `system/config/**`（policy 禁止）；也 **没有** 写配置工具。本 lane 不是假 inspect：

| kind | 行为 |
|------|------|
| `inspect` | wiki / `lookup_product_version` / `lookup_settings_field`（策略 settings 字段说明，**不是** data.json）/ 模块文档；说明应去配置页 |
| `mutate` | **缺口**：引导用户改产品配置页；**不假装能写**；不在 `handoff_work` 目标里 |

plan_confirm：有安全写工具后再钉。

---

## 实现状态（全 lane）

| Lane | 文档 | 白名单闸 | 备注 |
|------|------|----------|------|
| strategy | ✅ | ✅ | 探查 / scan·renew / handoff / entity report |
| tag | ✅ | ✅ | 探查 + `set_tag_enabled` |
| data_ops | ✅ | ✅ | describe / freshness·needing_renew |
| data_ext | ✅ | ✅ | 空 kind 只读；含 series_relation |
| config_ops | ✅ | ✅ inspect-only | **无写工具**（诚实缺口） |

契约冒烟：`executor/worker/__test__/test_work_scenario_smoke.py`。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-08 | **收口**：全 lane 闸 + ideate→plan_confirm + 五场景 + handoff 同轮换闸 + 非 strategy 补刀；decision/CSV 一键灌库不做 |
