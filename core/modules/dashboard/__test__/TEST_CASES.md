# 测试用例 — `modules.dashboard`

**模块：** `modules.dashboard` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

**本文件位置：** `__test__/`

---

## Scope

验证 Facade 契约、指标上限与未知指标拒绝、周期列表规则、列表默认不含退市、财报按季度排序，以及 K 线数据带上已披露财报事件和日频基本面。

**不覆盖**：BFF 路由、UI 渲染、真实行情质量。

## 用例

| 用例 | 说明 |
|------|------|
| `test_facade_exports` | 包根导出 Facade 与上限 |
| `test_normalize_rejects_unknown_and_overflow` | 未知指标和超过 5 个被拒绝 |
| `test_list_periods_always_includes_dwm` | 日周月始终出现 |
| `test_market_code_and_label` | 代码后缀对应沪市、深市、北交所 |
| `test_list_stocks_include_delisted` | 默认只有在市；打开开关后加上退市 |
| `test_load_finance_sorts_quarters` | 财报按季度从早到晚，缺季度的行丢掉 |
| `test_load_finance_unknown_stock` | 名单里没有的股票不能读财报 |
| `test_load_chart_includes_finance_events_and_daily_metrics` | K 线数据带上有披露日的财报事件和日频基本面 |
