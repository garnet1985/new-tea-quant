# Phase 2 Plan — DM domain → Contract 去重

**状态：** 起草中（待首迁服务拍板后开干）  
**依据：** [TODO.md](./TODO.md) Phase 2 原则；Phase 1 已完成  
**范围：** 把「业务数据分发」从 DM domain service 交还给 `DATA_KEY` 契约；**不**淘汰 DM  
**主模块：** `data_contract`（承接）+ `data_manager`（收缩）+ 调用方（strategy / bff / agent / tag）

---

## 1. 目标与完成标志

**目标：** 业务读写以契约为流通面；contract loader/saver 可直接依赖 Model / `infra.db`，不必经 DM domain 转一手。DM 保留表发现、非业务读写、样本宇宙、备份、以及**非 DATA_KEY 形**的编排原语。

**完成标志（整体）：**

1. 每个已迁 domain：contract loader **不再** `DataManager().…` 取业务行；逻辑在 contract 侧（或 shared 原语）。
2. DM 对应方法变为 **薄 shim → contract**（或已删，调用方已改契约）。
3. 策略 / BE 适配层对「系统基础业务数据」优先 `ContractIssuer` / `DATA_KEY`，不再直连 `dm.stock.kline…`（允许过渡 shim）。
4. 测试绿；DEC / ARCHITECTURE 边界改写：DM「Out of scope: DataKey」→「业务 DATA_KEY 流通归 contract」。

**非目标：**

- 系统 key 本阶段仍可不实现 save（写库继续 `data_source` / Model）。
- 不把一切 DB 访问赶进 contract（renew、backup、user_tables、filter 选项枚举等可留 DM）。
- 不做大爆炸：禁止一次改光所有 service + 全仓调用方。

---

## 2. 迁移原则（硬）

| # | 原则 |
|---|------|
| 1 | **增量闭环**：一次只迁一个 domain（或一组 macro 同构 key）；绿了再下一个 |
| 2 | **先 invert loader，再迁消费者**：contract → `infra.db`/Model；DM 旧 API 变 shim；再改 strategy/bff |
| 3 | **shim 可留一版**：保证旧调用不炸；测绿后删 shim 或标 deprecated（0.x 可直接删，若调用方已清） |
| 4 | **区分「通货」与「查询原语」**：能对齐 `DATA_KEY` 行式 payload 的 → contract；窗口日历推算、`filter_ids`、`load_filter_options`、`get_latest_completed_trading_date` 等 → **暂留 DM**（除非另开契约/服务） |
| 5 | **payload 形态以 Phase 1 schema 为准**：迁时不得偷偷改 canonical 行；若 DM 富 API 产出不同形，在 contract 边界归一 |
| 6 | **本分支每模块 version 最多 bump 一次**（若本分支已 bump 过则只改代码/文档头） |

---

## 3. 库存：DM domain ↔ 契约

### 3.1 对齐「业务通货」——应迁（读路径经 DM 的 contract loader）

| DM 入口（现状） | DATA_KEY(s) | 备注 |
|-----------------|-------------|------|
| `stock.kline`（`load` / `load_qfq*` / batch） | `stock.kline.{term}` | 最高流量；含复权拆分逻辑，**体量大** |
| `stock.kline` adj 事件 | `stock.adj_factor.events` | 可跟 kline 同波或紧随 |
| `stock.list`（`load` / `load_all` / `load_single` / `load_meta`） | `stock.list` | `filter_ids` / `load_filter_options` **非通货**，留 DM |
| `stock` ST | `stock.st_periods` | 映射干净 |
| moneyflow / indicators / corporate_finance | 对应 `stock.*` keys | 同构 date-ranged |
| `macro.*` | `macro.*` | 同构，可一批 |
| `index.*` list / kline / weight | `index.*` | |
| `sw.*` tree / stock_industry / kline | `sw.industry` / `stock.sw_industry` / `sw.industry.kline` | |
| `stock.tags`（标签行读写） | `tag`（及 userspace tag keys） | tag 模块强依赖；写路径敏感 |
| calendar 表行窗口 | `trade.calendar` | **注意**下方「留 DM」 |

### 3.2 明确暂留 DM（非 Phase 2 通货迁出）

| 能力 | 原因 |
|------|------|
| 表发现 / `get_table` / `initialize` / `rediscover_tables` | Facade 基础设施 |
| `user_tables` / `sample_universe` | 非 DATA_KEY 流通 |
| `db_cache` / `backup_and_restore` | 运维 / 缓存 |
| `calendar.get_latest_completed_trading_date` 及 real-world fetcher | 编排推算，不是行式契约 |
| `calendar.load_open_dates` 等「只要开市日 list」 | 可后置：由 contract 派生或专用 helper |
| `stock.list.filter_ids` / `load_filter_options` | 筛选 DSL，不是契约 payload |
| `stock.query_status_by_ids` | 可交易性组合查询；是否升格契约另议 |
| data_source renew 写库 | 系统写路径；与「系统 key 不实现 save」一致 |

### 3.3 调用方现状（迁消费者时对照）

- **已走 contract：** strategy 用户声明数据（`StrategyDataResolver` → `ContractIssuer`）
- **仍直连 DM：** scanner 日历/asof、price_factor `klines_loader`、decision_maker 部分、agent preview、bff stock_detail、sample_list_resolver、`stock_meta` 等
- **contract loader 全部经 DM：** Phase 2 首刀就在这里（invert）

---

## 4. 单服务闭环步骤（模板）

对每个候选 domain：

1. **盘点 API**：列出 DM 公开方法 → 标「进 contract」/「留 DM」/「删」  
2. **搬逻辑**：把「进 contract」的查表 / 变换移入对应 `loader.py`（或 contract 包内 private helper）；依赖 `get_table`/Model/`infra.db`，**不**再 `DataManager().stock…`（允许临时用 `DataManager().get_table` 若表门面仍在 DM）  
3. **DM shim**：旧方法调 `ContractIssuer` 或直接调抽出的 helper（优先 helper，避免 DM→Issuer 环）  
4. **测：** 原 DM UT + data_contract UT + 1～2 个关键调用方 smoke  
5. **改调用方（可选同 PR 或紧随）：** strategy/bff 改 `DATA_KEY`  
6. **删 shim（可选）：** 调用方清零后删除  
7. **回写：** 本 plan 进度表 + DM/contract DEC 边界句

**环依赖注意：** `DataManager` 初始化 / 表注册 不得 import `ContractIssuer`。shim 若必须发契约，用延迟 import，或抽 **无 Facade 依赖** 的 shared reader 供两边调用。

---

## 5. 建议波次

| 波次 | 内容 | 理由 |
|------|------|------|
| **W0** | 本文 + TODO 勾选；拍板首迁服务 | 对齐范围 |
| **W1（首迁）** | 建议：`stock.st_periods` **或** 一组 `macro.*` | 映射 1:1、调用面小，验证 invert + shim 模板 |
| **W2** | `trade.calendar` 行加载（contract 直读表）；日历推算 API 留 DM | 引擎高频，但与推算拆开 |
| **W3** | `stock.list` 行加载 / meta；filter 留 DM | 可交易性依赖 list 字段 |
| **W4** | `stock.kline` + adj events（含 qfq_split） | 最大收益 / 最大风险，模板成熟后再做 |
| **W5** | moneyflow / indicators / corp_fin / index / sw | 同构扫尾 |
| **W6** | tag 读写边界 | 与 tag 模块写路径一起审 |
| **W7** | 消费者批量切 contract；删无用 shim | 收官 |

> 若你更想先啃 K 线：可将 W4 提前为 W1，但首 PR 必须仍遵守「单闭环」，且先抽出 qfq_split 原语再接线。

---

## 6. 待拍板（开写代码前）

1. **首迁服务：** `stock.st_periods` / `macro.*` 一批 / 直接 `stock.kline`？  
2. **`DataManager.get_table` 是否算合法底层？** 建议 Phase 2 允许 contract loader 经 DM **仅** `get_table`（或将来 `infra.db` 表注册），禁止经 `stock.kline` 等 domain。  
3. **shim 寿命：** 同 PR 删 vs 留一版给外部脚本？

---

## 7. 进度

| 项 | 状态 |
|----|------|
| Phase 2 plan 起草 | **本文件** |
| 首迁服务拍板 | 待定 |
| W1 实施 | 未开始 |
