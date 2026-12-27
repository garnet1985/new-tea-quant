# Dashboard API 文档

**模块：** `modules.dashboard` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**。

术语见 [glossary.yaml](./glossary.yaml)。架构见 [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `Dashboard`；类型从 [`contracts.py`](./contracts.py) 导入。

---

## Dashboard

**描述：** 股票数据看板门面（静态 API，勿实例化）

### list_stocks

`Dashboard.list_stocks(include_delisted: bool = False) -> list[dict]`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 返回股票列表。默认只含在市；`include_delisted` 为真时加上已退市。每项含 `id`、`name`、`market`（`SH` / `SZ` / `BJ`）、`market_label`（沪市 / 深市 / 北交所）、`board`（板块，如主板 / 创业板 / 科创板 / 北交所）、`industry`（申万一级）、`area`（地域）、`last_date`（该股日 K 线最后交易日，`YYYYMMDD`；没有日线时为空）、`list_status`（`L` 在市，`D` 退市）

### indicator_catalog

`Dashboard.indicator_catalog() -> list[dict]`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 返回可选指标，每项含 `key`、`label`。当前为 MA、EMA、BOLL、MACD、RSI、KDJ、ATR、OBV

### list_periods

`Dashboard.list_periods(stock_id: str) -> list[dict]`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 返回这只股票可切换的周期，每项含 `term`、`data_key`、`label`。日、周、月始终在；其它 `stock.kline.*` 仅在该股有数据时加入
- **错误：** 股票不在本机名单时抛 `ValueError`

### load_chart

`Dashboard.load_chart(stock_id: str, term: str = "daily", indicators: list[str] | None = None) -> dict`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 读取一只股票某个周期的前复权 K 线，并按所选指标计算图上序列。同时带上已披露财报事件和日频基本面，供图上标披露日、悬停查看
- **参数：**
  - `stock_id`：股票代码
  - `term`：周期，默认 `daily`
  - `indicators`：指标 key 列表，最多 `Dashboard.MAX_INDICATORS`（5）个；空则只返回 K 线
- **返回：** `stock_id`、`name`、`term`、`data_key`、`periods`、`indicators`、`candles`、`indicator_series`、`finance_events`、`daily_metrics`
  - `finance_events`：每项含 `date`（披露日，`YYYYMMDD`）、`quarter`、`snapshot`（`eps`、`roe`、`netprofit_yoy`、`debt_to_assets`）。没有披露日的期不出现。按披露日从早到晚
  - `daily_metrics`：每项含 `date` 以及 `pe_ttm`、`pb`、`turnover_rate`、`volume_ratio`、`total_market_value`（总市值，万元）。按交易日从早到晚
- **错误：** 股票不存在、周期不可用、指标未知或超过上限时抛 `ValueError`

### load_finance

`Dashboard.load_finance(stock_id: str) -> dict`

- **类型：** `staticmethod`
- **状态：** `beta`
- **描述：** 读取一只股票的季频财报。`reports` 按 `quarter` 从早到晚排列；没有财报时 `reports` 为空列表
- **返回：** `stock_id`、`name`、`fields`（每项含 `key`、`label`、`unit`：`per_share` / `pct` / `ratio` / `money`，以及 `group`：`per_share` / `profitability` / `growth` / `earnings` / `leverage`）、`reports`（每项含 `quarter`、`ann_date`、`values`）
- **错误：** 股票不在本机名单时抛 `ValueError`

### MAX_INDICATORS

`Dashboard.MAX_INDICATORS -> int`

- **状态：** `beta`
- **描述：** 一次最多叠加的指标个数，当前为 5
