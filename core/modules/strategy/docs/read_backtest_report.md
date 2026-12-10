# 怎么读回测报告

**对象：** 分层诊断「改钩子还是改资金」。Agent 用 `read_report`；数字只来自工具摘要。

## 三层各问什么

| 层 | 问题 | 差时先改 |
| --- | --- | --- |
| 机会盘点 `enum` | 有没有信号？太稀/太集中？ | `is_opportunity`、股票池、`min_required_records`、指标字段 |
| 价格 `price` | 单笔（无资金上限）赚不赚？跳过多不多？ | `goal`、成交假设 |
| 资金 `portfolio` | 有限资金下账户与回撤 | `portfolio.allocation`、本金；信号层先别动 |

## Agent 读法

- 默认一次：`read_report(kind=execution, layers=["enum","price"])`
- 资金另读：`layer=portfolio`（或 layers 含 portfolio）
- 机会为 0：先核 hooks/indicators 字段名（禁止臆造 `ma_ma20`），见 [use_strategy_hooks.md](./use_strategy_hooks.md) / [use_indicators.md](./use_indicators.md)
- 明细榜/单股曲线：仅用户点名时再读 entity / sim_series

## 夏普

资金层账户夏普口径见 [how_sharpe_is_calculated.md](./how_sharpe_is_calculated.md)；不要用价格层 ROI「拼」夏普。
