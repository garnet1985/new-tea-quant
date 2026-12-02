# Market Rules 架构

**模块：** `modules.market_rules` · **版本：** `0.1.0`

**最低支持核心版本：** `>=0.5.0`

## 结构

```mermaid
flowchart TD
  cli[CLI ls market_rules] --> facade[MarketRules]
  strategy[strategy boot] -->|mount| facade
  facade --> loader[loader JSON merge]
  loader --> coreJson[module markets/*.json]
  loader --> userJson[userspace system/config/markets]
  facade --> ruleset[current MarketRuleset]
  ruleset --> services[amplitude lot matching settlement]
```

## 边界

- 规则配置在 JSON；userspace 深合并或仅 userspace 新增 id。
- 不负责行情与数据 pack；`data_key` 仅声明引用。
- 同进程同时只挂一套 current。
