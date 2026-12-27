# Dashboard — 架构

**模块：** `modules.dashboard` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

## 职责与边界（结论）

看板读取本机已有的股票、股票 K 线、季频财报和日频基本面。列表默认只含在市股票，勾选后加上已退市；每行带市场、板块、申万一级、地域和日线截止日期。界面可按市场、板块、类别、地域过滤。打开后按周期给出前复权蜡烛图，并按用户选择计算最多 5 个常用指标。K 线用虚线标出财报披露日；悬停一根 K 线时写出当时已披露的核心财报，以及该日或该根对应交易日的市盈率、市净率、换手率、量比和总市值。财报按季度列出指标；摘要标题写出年份和季度，其余分组宽屏左右两栏。选一期作为对比基准后，其它期对照它给出差额、变化和涨跌。

**不做：** 拉取行情、指数或行业看板、保存自选、买卖建议。

## 架构图

```mermaid
flowchart TB
  Caller --> Facade[Dashboard]
  Facade --> Stocks[股票列表]
  Facade --> Periods[可用周期]
  Facade --> Kline[契约读取 K 线]
  Facade --> Finance[契约读取财报]
  Facade --> Daily[契约读取日频指标]
  Facade --> Ind[指标计算]
  Stocks --> DM[DataManager]
  Periods --> DC[ContractIssuer]
  Kline --> DC
  Finance --> DC
  Daily --> DC
  Ind --> Indicator
```

## 主路径

```mermaid
sequenceDiagram
  participant User as 界面
  participant Dash as Dashboard
  participant List as 股票列表
  participant K as K 线契约
  participant F as 财报契约
  participant D as 日频指标契约
  participant I as Indicator
  User->>Dash: 列出股票
  Dash->>List: 股票名单
  User->>Dash: 打开某只股票的 K 线
  Dash->>K: 按周期读 K 线
  Dash->>I: 计算所选指标
  Dash->>F: 读已披露财报
  Dash->>D: 读日频基本面
  Dash-->>User: 蜡烛、指标序列、披露日与悬停用指标
  User->>Dash: 打开某只股票的财报
  Dash->>F: 读季频财报
  Dash-->>User: 按季度排列的指标
```

## 依赖（结论）

| 依赖 | 用途 |
|------|------|
| `modules.data_manager` | 股票列表、板块、申万一级、地域、日线截止日期 |
| `modules.data_contract` | `stock.kline.*`、`stock.finance.quarterly` 与 `stock.indicators.daily` 取数与目录 |
| `modules.indicator` | 常用指标计算 |

被依赖方：BFF（`/v1/dashboard/*`）、UI（数据看板页）。
