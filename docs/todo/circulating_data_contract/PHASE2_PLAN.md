# Phase 2 Plan — 业务数据统一走 Data Contract

**状态：** 顺序已拍板；Track A 进行中  
**依据：** [TODO.md](./TODO.md)；Phase 1 已完成  
**主模块：** `data_contract` + `data_manager` + strategy / tag 等调用方

---

## 0. 总顺序（已拍板 · 勿并行抢跑）

```text
1. Track A  全部系统 contract loader：离开 DM domain，改为表 / Model（经 get_table 或等价）
2. Prune    清理「已上交且已无调用方」的 DM 业务 API
3. Track B  以 DM 里**仍残留的业务数据 API** 为清单，逐个清掉散落调用（strategy/tag/bff…）→ 改 ContractIssuer
```

| 阶段 | 目标 | 不做 |
|------|------|------|
| **A** | contract 底层从「经 DM domain」变成「直接操作表」；领域查询逻辑上交到 loader（或 contract 包内 helper） | 暂不改 strategy/tag 调用面 |
| **Prune** | 删掉或收掉已无引用的 DM domain 方法 | 仍有调用的 API 留下，作为 B 的清单入口 |
| **B** | 按残留 DM 业务 API，把外部直连换成 `DATA_KEY` | 非通货原语（`filter_ids`、日历推算等）可留 |

**理由：** A 直接、少技术债；先让通货自给自足，再剪 DM，最后用「DM 还剩什么业务 API」驱动换币，避免两边同时改。

```mermaid
flowchart TB
  A[A: invert 全部 contract loader] --> P[Prune: 无调用的 DM 业务 API]
  P --> B[B: 按残留 API 清 strategy/tag/bff…]
```

---

## 1. Track A 完成标志

1. 每个系统 contract loader：**不**调用 `dm.stock.*` / `dm.macro.*` / `dm.sw.*` 等 domain；允许 `DataManager().get_table(...)`（表注册门面）或后续更直接的 Model/`infra.db`。  
2. 原 domain 中「为该 key 服务的行加载逻辑」落在 contract 侧（loader / 同包 helper）。  
3. 相关 data_contract UT 绿；行为与 invert 前一致（schema / entity_keys 不变）。

**底层约定（A 阶段）：** `get_table` 算合法过渡底层；**禁止**经 `stock.kline` / `macro.load_cpi` 等 domain。

---

## 2. Prune 完成标志

- 对每个已上交能力：全仓无 `dm.…` 业务调用 → 从 DM service 删除该方法（或整段 service）。  
- 仍被 strategy/bff/… 调用的 → **留下**，记入 §4 B 清单，不在 Prune 强删。

---

## 3. Track B 完成标志

- 残留「业务行读写」DM API 的外部调用改为 `ContractIssuer` / 已注入 contract。  
- 仅非通货原语可继续走 DM（见下）。

**暂留 DM（非 B 目标）：** 表发现 / `get_table` / initialize、user_tables、sample_universe、db_cache、backup、`get_latest_completed_trading_date`、`filter_ids` / `load_filter_options`、renew 写库等。

---

## 4. Track A 库存（loader 须 invert）

| DM domain（现状 loader 所经） | DATA_KEY(s) | A 状态 |
|-------------------------------|-------------|--------|
| `stock.st` | `stock.st_periods` | **已 invert** |
| moneyflow / indicators | 对应 keys | **已 invert** |
| `macro.*` | `macro.*` | **已 invert** |
| adj events | `stock.adj_factor.events` | **已 invert** |
| corp_fin | `stock.corporate_finance` | **已 invert** |
| `stock.list` | `stock.list` | **已 invert** |
| `index.*` | list / kline / weight | **已 invert** |
| `sw.*` | industry / stock map / kline | **已 invert** |
| calendar 行 | `trade.calendar` | **已 invert**（推算 API 仍留 DM） |
| `stock.kline` | `stock.kline.*` | **已 invert**（`_kline_qfq_io`；DM `load_qfq_split`/`load_batch` 薄 shim） |
| `stock.tags` | `tag` | **读路径已 invert**（`_tag_io`；写/scenario 管理仍在 DM TagDataService） |

### A 单 key 闭环

1. loader 改为 `get_table` + Model API（把 domain 里的组装/分组搬进 loader）  
2. 去掉对 `dm.stock.st` 等的引用  
3. 跑 data_contract（及该 loader）测试  
4. 回写本表状态；**不**在本步强改外部调用方  

---

## 5. Track B 预览（A+Prune 后按残留 API 填）

A 结束后扫描仍存在的 `DataManager().stock|macro|…` 业务调用，再填具体表。已知预览（不必现在改）：

- strategy：`klines_loader` / `default_load_bars` / scanner asof / `stock_meta` / shibor  
- bff：`stock_detail` ST overlapping、kline  
- tag：`stock.tags` 读写  
- `stock.query_status_by_ids` 等组合查询另议  

---

## 6. 进度

| 项 | 状态 |
|----|------|
| 总顺序拍板（A → Prune → B） | **已拍板** |
| A：系统 contract loader 全部离 DM domain | **完成**（tag 写路径仍在 DM，属 Prune/B） |
| Prune | 未开始 |
| B | 未开始 |
