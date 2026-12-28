# Market Rules 架构

**模块：** `modules.market_rules` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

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

## 主路径

启动时挂上一个市场。系统自带的 json 和 userspace 里的同名文件合成一份。之后回测只问「当前这份」，不再把市场编号传来传去。

```mermaid
sequenceDiagram
  participant Boot as 启动
  participant Rules as MarketRules
  participant Disk as 规则文件
  participant Run as 回测
  Boot->>Rules: mount
  Rules->>Disk: 读系统规则
  Rules->>Disk: 读 userspace 同名覆盖
  Rules-->>Boot: 当前市场
  Run->>Rules: 问某一天的涨跌停或费率
  Rules-->>Run: 按那天生效的条目
```

同一进程里只有一份当前市场。涨跌幅和费用可以带生效日期，查询带上日期就用那天的，不带日期就用还没过期的。开收盘时段写在规则里；哪一天开市仍由交易日历决定。

## 边界

- 规则配置在 JSON；userspace 深合并或仅 userspace 新增 id。
- 不负责行情与数据 pack；`data_key` 仅声明引用。`period_provider` / `lot_field_provider` 由调用方注入已 load 快照，热路径不打库。
- 同进程同时只挂一套 current。

## 相关文档

- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
- [README](../README.md)
