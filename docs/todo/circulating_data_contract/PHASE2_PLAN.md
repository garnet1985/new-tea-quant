# Phase 2 Plan — 业务数据统一走 Data Contract

**状态：** 双轨目标已对齐（待选首刀）  
**依据：** [TODO.md](./TODO.md)；Phase 1 已完成  
**范围：** 两件大事并行，**不**淘汰 DM  
**主模块：** `data_contract` + `data_manager` + **strategy / tag**（重点）+ 其它业务调用方

---

## 0. 大目标（两个，同等重要）

| 轨 | 目标 | 一句话 |
|----|------|--------|
| **A · 上交** | 清理 DM 里与「业务数据分发」重复的逻辑，上交给 data_contract | contract loader 直连表/`infra.db`；DM domain 变薄或消失 |
| **B · 换币** | strategy / tag 等模块里**用 DM 做业务数据处理**的路径，改成 `DATA_KEY` / `ContractIssuer` 通用模式 | 引擎内部基础数据与用户声明数据同一套通货 |

二者可 **并行**：B 不必等 A 做完——调用方先改 `ContractIssuer.issue(...)`，底层 loader 暂时仍经 DM 也算「已换币」；A 再拆掉中间商。

```mermaid
flowchart LR
  subgraph today["现状"]
    S1[strategy/tag 业务读] -->|直连| DM[DataManager domain]
    S2[用户声明数据] --> DC[ContractIssuer]
    DC --> DM
    DM --> DB[(表 / infra.db)]
  end
  subgraph target["目标"]
    T1[strategy/tag 业务读] --> DC2[ContractIssuer / DATA_KEY]
    T2[用户声明数据] --> DC2
    DC2 --> L[contract loader]
    L --> DB2[(表 / infra.db)]
    DM2[DM] -.->|仅非通货原语 / get_table| DB2
  end
```

---

## 1. 完成标志

### Track A（上交）

1. 已迁 domain：contract loader **不再**经 `dm.stock.kline` 等 domain 取业务行。  
2. DM 对应方法：薄 shim / 已删。  
3. DM / contract DEC：业务 `DATA_KEY` 流通归 contract。

### Track B（换币）— **strategy / tag 优先**

1. strategy / tag 中「读业务行数据」不再直连 `DataManager().stock.*` / `macro.*` 等 domain API；改为 `ContractIssuer` + `DATA_KEY`（或已注入的 contract 实例 / `until`）。  
2. 允许保留的 DM 调用仅限 **非通货原语**（见 §3.2）：`filter_ids`、`get_latest_completed_trading_date`、`get_table`（过渡）、`normalize_delist_date` 等。  
3. 用户声明路径与引擎内部基础数据路径在「怎么拿业务数据」上一致。

**非目标：** 系统 key 实现 save；一切 DB 赶进 contract；大爆炸全仓改完。

---

## 2. 原则（硬）

| # | 原则 |
|---|------|
| 1 | **双轨并行**：A 按 domain 闭环；B 按调用点闭环；互不阻塞 |
| 2 | **B 可先于 A**：先切调用面到 Issuer，再 invert loader |
| 3 | **区分通货 vs 原语**：行式业务 payload → contract；筛选 DSL / 日历推算 / 表门面 → 暂留 DM |
| 4 | **增量**：一次一个 domain **或** 一组相关调用点；测绿再下一个 |
| 5 | **payload 以 Phase 1 schema 为准**；禁止调用方偷偷依赖 DM 私有富返回形而不走契约 |
| 6 | **环依赖**：DM 初始化不得 import `ContractIssuer`；抽 shared reader 或延迟 import |
| 7 | 本分支每模块 version **最多 bump 一次** |

---

## 3. Track A 库存：DM domain ↔ 契约

### 3.1 应上交（业务通货）

| DM 入口 | DATA_KEY(s) | 备注 |
|---------|-------------|------|
| `stock.kline`（含 qfq / batch） | `stock.kline.{term}` | 最高流量 |
| adj 事件 | `stock.adj_factor.events` | |
| `stock.list` 行 / meta | `stock.list` | filter 另论 |
| ST | `stock.st_periods` | |
| moneyflow / indicators / corp_fin | 对应 keys | |
| `macro.*` | `macro.*` | |
| `index.*` / `sw.*` | 对应 keys | |
| `stock.tags` 行读写 | `tag` / userspace tag keys | 与 Track B tag 写路径一起 |
| calendar **行窗口** | `trade.calendar` | 推算 API 留 DM |

### 3.2 暂留 DM（非通货）

表发现 / `get_table` / initialize、user_tables、sample_universe、db_cache、backup、  
`calendar.get_latest_completed_trading_date`、`filter_ids` / `load_filter_options`、  
`query_status_by_ids`（另议）、data_source renew 写库。

### 3.3 Track A 单 domain 闭环

盘点 API → 逻辑进 loader（可用 `get_table`）→ DM shim → 测 →（可选）消费者已在 B 切完则删 shim → 回写进度。

---

## 4. Track B 库存：strategy / tag 业务读

### 4.1 已走契约（保持）

| 位置 | 模式 |
|------|------|
| `StrategyDataResolver` + `JobBundleLoader` / `GlobalEntityLoader` | 用户/系统声明 → `ContractIssuer.issue`（含 `stock.list` / `trade.calendar` 系统 global） |
| tag `data_settings` / `entity_list_resolver` / engines `data_loader` | 声明数据 → `ContractIssuer` |

### 4.2 应换币（业务行仍直连 DM）— **重点**

| 模块 | 调用点 | 现状 | 目标 DATA_KEY / 模式 |
|------|--------|------|----------------------|
| strategy | `price_factor/helpers/klines_loader.py` | `dm.stock.kline.load_qfq_split` | `stock.kline.daily`（issue + params） |
| strategy | `decision_maker/info.py` `default_load_bars` | `dm.stock.kline.load_qfq` | 同上（+ until/as_of 语义） |
| strategy | `scanner/helpers/calendar_asof.py` `_load_by_entity` | `dm.stock.kline.load_batch` | `stock.kline.daily` load_batch / issue |
| strategy | `helpers/stock_meta.py` | `dm.stock.list.load_meta` / `load_all` | `stock.list`（注意 ProcessPool：禁止 worker 内新开 DM——改契约后仍须主进程注入或 payload 带 meta） |
| strategy | `portfolio/.../risk_free.py` | `dm.macro.load_shibor` | `macro.shibor` |
| strategy | `decision_maker/engine.py` `load_info` | `dm.stock.load_info` | 收敛到 `stock.list` / 已有 meta，避免第三套 |
| tag | `tag.py` → `data_mgr.stock.tags` | 标签结果读写走 DM tag service | 长期：`tag` / scenario key 的 load+save；短期可 shim |
| tag | `tag_visualization` / `tag_ui_catalog` | 经 DM 取数/表 | 业务行 → contract；目录/元数据另议 |

### 4.3 可留 DM（strategy/tag 内原语，不叫「业务通货」）

| 调用点 | 原因 |
|--------|------|
| `sample_list_resolver` → `filter_ids` | 筛选 DSL |
| `global_entity_loader` / scanner → `get_latest_completed_trading_date` | 编排推算 |
| `DataManager.normalize_delist_date` | 纯函数式工具（可再迁 utils，非契约） |
| `pipeline` 里 `DataManager()` 仅 initialize / block_reason | 基础设施 |
| `event_timeline` → `get_table("sys_data_stock_list")` | 过渡底层；理想收束到 `stock.list` |

### 4.4 Track B 单调用点闭环

1. 确认目标 `DATA_KEY` 与 params（start/end/entity…）  
2. 改为 `ContractIssuer.issue(..., fill_in_data=True)` 或复用已加载 contract / `until`  
3. 对齐 Phase 1 schema 字段（勿再依赖仅 DM 才有的隐式列名，除非 schema 已声明）  
4. 单测改 mock Issuer 或 contract，去掉对 `DataManager.stock.*` 的断言  
5. 回写本表状态  

---

## 5. 建议波次（双轨交织）

| 波次 | Track | 内容 |
|------|-------|------|
| **W0** | — | 本文对齐（已完成意图） |
| **B1** | B | strategy：`klines_loader` + `default_load_bars` → `stock.kline.daily` |
| **B2** | B | strategy：scanner `calendar_asof` K 线 batch → contract |
| **B3** | B | strategy：`stock_meta` / decision `load_info` → `stock.list`（兼顾进程池注入） |
| **B4** | B | portfolio `macro.shibor`；其它零散 macro |
| **A1** | A | 小 domain 验证 invert 模板（`stock.st_periods` 或 `macro.*`） |
| **A2** | A | `stock.kline` invert（在 B1/B2 之后或交错，收益最大） |
| **B5 / A3** | B+A | tag 结果读写：`stock.tags` → tag 契约 save/load |
| **…** | 两边 | 扫尾 index/sw/moneyflow；删无用 shim |

> **推荐开工顺序：** 先 **B1**（换币体感强、契约已有），同时或紧随 **A1**（上交模板）。不要把 B 全部压到收官。

---

## 6. 待拍板

1. **首刀：** B1（strategy K 线换币）vs A1（小 domain invert）vs 并行两个小 PR？  
2. **`get_table`：** contract loader 允许经 DM 仅取表？建议 **是**。  
3. **tag 写路径：** 是否本 Phase 要求走 contract `save`（系统 tag key 现阶段仍无 save）——可能要先给 tag 结果 key 接 saver，或继续 DM shim 并标债。

---

## 7. 进度

| 项 | 状态 |
|----|------|
| 双轨目标写入 plan | **本文件** |
| strategy/tag 业务直连盘点 | §4 |
| 首刀拍板 | 待定 |
| B1 / A1 实施 | 未开始 |
