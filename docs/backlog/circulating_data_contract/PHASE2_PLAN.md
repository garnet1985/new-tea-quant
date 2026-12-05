# Phase 2 Plan — 业务数据统一走 Data Contract

**状态：** Track A / Prune 两轮 / Track B 主读路径完成；命名 `loader→contract` 完成；余 tag 写另议  
**依据：** [TODO.md](./TODO.md)；Phase 1 已完成  
**主模块：** `data_contract` + `data_manager` + strategy / tag 等调用方

---

## 0. 总顺序（已拍板）

```text
1. Track A  ✅ 系统 contract 实现离 DM domain
2. Prune    ✅ 首轮：删零外部调用的已上交 API；残留列入 B
3. Track B  ✅ 主业务行读 → ContractIssuer（日历推算 / filter DSL / tag 写留 DM）
4. 命名     ✅ loader.py→contract.py；BaseContract；meta.contract；issued.py
```

---

## 1. Track A — 完成

系统 contract 一律经 `get_table` / `_table_io` / `_kline_qfq_io` / `_tag_io`；不经 `dm.stock.*` domain。  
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
| `stock.st.load_overlapping` | ~~业务调用已切~~；DM 内 `query_status_by_ids` 仍用 | `stock.st_periods` |
| `stock.tags`（写/元数据） | tag 模块 | 长期 tag save；短期留 |
| `stock.corporate_finance.load_trend` | ~~业务调用已切~~ | `stock.finance.quarterly` |
| `macro.load_shibor` / `load_gdp` | ~~业务调用已切~~ | `macro.shibor` / `macro.gdp` |
| `index.load_list` | ~~freshness 已切~~ | `index.list` |
| `sw.load_quote_list` | ~~ds / freshness 已切~~ | `sw.industry.list` |
| `calendar.load_open_dates` / `get_latest_completed_*` | BE / strategy | 开市日可派生自 `trade.calendar`；**推算 API 可留** |
| `stock.load_info` / `query_status_by_ids` | ~~decision / bff 已切~~；DM 方法可下轮剪 | list + st 组合 |

### Prune 二轮（已完成）

| 删除 | 说明 |
|------|------|
| `MacroService` / `DataManager.macro` | 宏观行读已上交 `macro.*` |
| `SwIndustryService` / `DataManager.sw` | 已上交 `sw.*` / `stock.sw_industry` |
| `CorporateFinanceService` / `StPeriodService` | 已上交 finance / st_periods；状态合并进 `merge_status_tags_by_ids` |
| `StockService.load_info` / `query_status_by_ids` / `load_with_latest_price` | 无外部调用 |
| `IndexService` 行读/写 API | 仅留 `sync_list_from_config` |

仍留 DM（**终态保留，不是未迁完**）：

- `stock.list.filter_ids` / `load_filter_options`（维度 DSL）
- `get_table` / K 线表级探针（`kline_contract` 最新日 / 当日宇宙；与 `_table_io` 同级）
- `stock.tags` 写与 scenario（tag 模块自行处理）
- `calendar` 推算 API
- `index.sync_list_from_config`
- 编排态 `DataManager()` 实例（如 scanner pipeline / worker restore；**非业务行读**）

---

## 3. Track B — 进度与下一步

按上表「刻意保留」逐个把 **业务行读** 改为 `ContractIssuer`；`filter_ids` / 日历推算等原语可留。

| 项 | 状态 |
|----|------|
| strategy：`klines_loader` / `default_load_bars` / scanner asof | **已切**（`helpers/kline_contract.py`） |
| strategy：`StockMetaHelper`（list 行 + 申万 L1 名） | **已切**（`stock.list` + `stock.sw_industry`） |
| strategy：scanner `load_kline_latest_date` / `stocks_with_kline` | **已切**（`kline_contract` 表级原语，不经 `dm.stock.kline`） |
| strategy：`filter_ids`（sample） | **留 DM**（维度 DSL，非行通货） |
| bff chart / agent `preview_data_rows` kline | **已切**（`ContractIssuer` → `stock.kline.*`） |
| bff ST / finance / GDP layers + portfolio shibor | **已切** |
| bff `query_stock_status` + decision `_default_name` | **已切** |
| bff / portfolio / tag viz：`sys_data_stock_list` 显名 | **已切**（`StockMetaHelper` / `stock.list`） |
| data_source freshness / renew 依赖 list | **已切** |
| tag 写路径 | 另议 |
| 命名：`loader`→`contract` / `issued` | **已切**（`data_contract` 0.5.1） |

---

## 4. 总进度

| 项 | 状态 |
|----|------|
| A | **完成** |
| Prune 首轮 | **完成** |
| Prune 二轮（macro/sw/corp_fin/st/index 行读） | **完成** |
| B strategy kline | **完成** |
| B strategy stock_meta | **完成** |
| B scanner kline meta | **完成** |
| B bff / agent kline | **完成** |
| B macro / corp_fin / st（主读） | **完成** |
| B status / load_info / ds list | **完成** |
| B stock list 显名（bff/portfolio/tag viz） | **完成** |
| 命名 loader→contract | **完成** |
| B tag 写 | 另议 |
| Prune 二轮 | **完成** |
