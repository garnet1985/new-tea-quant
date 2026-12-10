---
title: 市场规则
aliases:
  - market rules
  - market_id
  - trading calendar
  - 市场规则
  - 交易日历
  - 涨跌停
  - fees
  - fee_components
  - 手续费
summary: 交易制度与费率 SSOT 在模块 market_rules；本页只作助手入口，细节以模块文档为准。
---

# 市场规则（助手入口）

**试点：正文 SSOT 在模块，不在本 wiki 复制。**

- 用法 / 内置市场 / 怎么配：读模块 `market_rules` 的 `USER_GUIDE.md`（工具 `read_file` root=module_doc）
- 公开 API：同模块 `API.md`
- 费率不在策略 `settings.fees`：见模块 `DECISIONS.md` DEC-05（`costs.fee_components`）

策略用 `market_id` 选用市场；运行期 `MarketRules.mount` / `current()`。不要在 wiki 里维护第二份市场列表或费率表——易与模块文档漂移。
