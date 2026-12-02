# General Market Support — 已收口

**本专题（国际股票壳 + 日内/亚日框架能力）已收口。**  
调研草稿保留：[market_rules_research/](./market_rules_research/)。

## 已落地（摘要）

- `market_rules`：多市场 JSON + session → 日历/时钟轴  
- 双轴：`bar_interval`（形态 `Nm|Nh|Nd`）建推进轴；`data.base.data_key` 只读 bar  
- 取数：回放 / DM **只**发 `base_data_key`；轴类型读契约 `meta.base_time_field`  
- 演示脚手架：空表 `sys_data_stock_intraday_klines` + 契约 `stock.kline.1h`  
- 护栏：`test_user_5m_guardrail.py`（假 userspace 契约，防内置绑定回潮）  
- 烟测：`scripts/smoke_intraday_1h.py`

## 明确不在 scope

内置真港美/分钟行情、vendor token、正式 data pack。

## 余项去向

择机抛光（bar 标签 DEC、UI timeframe、亚日 `load_batch` IN、identity 复权/日 MTM 可见限制等）→ [`../module_cleanup_backlog/TODO.md`](../module_cleanup_backlog/TODO.md)。
