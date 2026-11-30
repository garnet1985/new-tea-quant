# Phase 2 Plan — 业务数据统一走 Data Contract

**状态：** Track A / Prune 首轮完成；Track B 进行中（strategy/bff/agent 主读路径多已切）  
**依据：** [TODO.md](./TODO.md)；Phase 1 已完成  
**主模块：** `data_contract` + `data_manager` + strategy / tag 等调用方

---

## 0. 总顺序（已拍板）

```text
1. Track A  ✅ 系统 contract loader 离 DM domain
2. Prune    ✅ 首轮：删零外部调用的已上交 API；残留列入 B
3. Track B  进行中：按残留 DM 业务 API → ContractIssuer
```

---

## 1. Track A — 完成

系统 loader 一律经 `get_table` / `_table_io` / `_kline_qfq_io` / `_tag_io`；不经 `dm.stock.*` domain。  
tag **写** / scenario 管理仍在 `TagDataService`（非本 Phase 系统 key save）。

---

## 2. Prune — 首轮结果

### 已删除（零外部调用）

| 项 | 说明 |
|----|------|
| `StockIndicatorsService` / `StockMoneyflowService` / `DateRangedTableService` | 已上交 contract；无外部 `dm.stock.indicators|moneyflow` |
| `KlineService` adj CRUD：`load/save/delete/update_adj_factor_*` | 读已上交 adj contract；全仓无调用 |
| 相关死私有批量 adj 加载 helper | 随 batch shim 后无引用 |

### 刻意保留（仍有外部业务调用 → **Track B 清单**）

| DM API / 入口 | 主要调用方 | 目标 DATA_KEY / 备注 |
|---------------|------------|----------------------|
| `stock.kline.load*` / `load_batch` / `load_qfq*` | ~~strategy / bff chart / agent preview 已切~~；仍有 experiments | `stock.kline.daily` |
| `stock.list.*`（含 `filter_ids` / `load_filter_options` / `load_meta`） | ~~strategy `StockMetaHelper` 已切~~；仍有 filter_ids（可留）+ cli/agent/ds/bff 行读 | 行数据 → `stock.list`；**filter DSL 可留 DM** |
| `stock.st.load_overlapping` | ~~bff chart layer 已切~~；仍有 `query_status_by_ids` | `stock.st_periods` |
| `stock.tags`（写/元数据） | tag 模块 | 长期 tag save；短期留 |
| `stock.corporate_finance.load_trend` | ~~bff chart layer 已切~~ | `stock.finance.quarterly` |
| `macro.load_shibor` / `load_gdp` | ~~risk_free / bff GDP layer 已切~~ | `macro.shibor` / `macro.gdp` |
| `index.load_list` | data_source freshness | `index.list` |
| `sw.load_quote_list` | data_source | `sw.industry.list` 族 |
| `calendar.load_open_dates` / `get_latest_completed_*` | BE / strategy | 开市日可派生自 `trade.calendar`；**推算 API 可留** |
| `stock.load_info` / `query_status_by_ids` | decision | list + st 组合；另议 |

### 仍挂在 DM、仅内部/UT、可下轮再剪（非 B 阻塞）

`macro.load_cpi|ppi|pmi|money_supply|lpr`、`index.load_indicator|load_weight`、`sw.load_tree|load_kline|load_stock_industry` — 外部业务调用已空，可再开一轮纯删方法（保留 UT 或改测 contract）。

---

## 3. Track B — 进度与下一步

按上表「刻意保留」逐个把 **业务行读** 改为 `ContractIssuer`；`filter_ids` / 日历推算等原语可留。

| 项 | 状态 |
|----|------|
| strategy：`klines_loader` / `default_load_bars` / scanner asof | **已切**（`helpers/kline_contract.py`） |
| strategy：`StockMetaHelper`（list 行 + 申万 L1 名） | **已切**（`stock.list` + `stock.sw_industry`） |
| strategy：`filter_ids`（sample） | **留 DM**（维度 DSL，非行通货） |
| bff chart / agent `preview_data_rows` kline | **已切**（`ContractIssuer` → `stock.kline.*`） |
| bff ST / finance / GDP layers + portfolio shibor | **已切** |
| `query_status_by_ids` / `load_info` 组合 | 另议（复合状态） |
| tag 写路径 | 另议 |

---

## 4. 总进度

| 项 | 状态 |
|----|------|
| A | **完成** |
| Prune 首轮 | **完成** |
| Prune 二轮（macro/index/sw 空方法） | 可选 |
| B strategy kline | **完成** |
| B strategy stock_meta | **完成** |
| B bff / agent kline | **完成** |
| B macro / corp_fin / st（主读） | **完成** |
| B 复合状态 / tag 写 | 另议 |
