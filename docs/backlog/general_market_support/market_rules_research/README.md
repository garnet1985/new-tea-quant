# Market Rules Research — 归档（只读）

> **状态：归档。** 股票市场规则调研与设计草稿；落地实现见 `core/modules/market_rules/`。  
> 原名语境里的「MP / market_profile」已改名为 **MarketRules**，勿再按改造计划推进本目录。

本阶段历史范围：仅股票 equity（A / 港 / 美等）；期货等另轨见 [futures.md](./futures.md)。

## 文档索引

| 文档 | 说明 |
|------|------|
| [china_a_stock.md](./china_a_stock.md) | A 股规则收集 |
| [hong_kong.md](./hong_kong.md) | 港股 |
| [us_stock.md](./us_stock.md) | 美股 |
| [COMMON_RULES.md](./COMMON_RULES.md) | 股票共性维度 |
| [MP_DESIGN.md](./MP_DESIGN.md) | 设计草稿（历史名 MP；实现为 MarketRules） |
| [futures.md](./futures.md) | 期货备忘（另轨） |
| [examples/](./examples/) | 配置示例草稿 |

正式配置 SSOT：`core/modules/market_rules/markets/*.json`。  
长期扩展（forex/crypto、按 list 字段分层等）→ [`../../module_cleanup_backlog/TODO.md`](../../module_cleanup_backlog/TODO.md)。
