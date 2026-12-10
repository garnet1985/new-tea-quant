---
title: 策略 settings 怎么配
aliases:
  - settings
  - 止盈止损
  - goal
  - stages
  - 配置
  - fees
  - 手续费
  - 费率
  - stock_list_filter
  - sampling
  - to_sample_list
summary: 策略 settings SSOT 在模块 strategy；费率在 market_rules。
---

# 策略 settings 怎么配（助手入口）

**正文 SSOT 在模块，不在本 wiki 复制。**

- 字段与 goal / `stock_list_filter` / sampling：模块 `strategy` 的 `USER_GUIDE.md`（策略 settings 配置详解）
- 手续费：模块 `market_rules` 的 `USER_GUIDE.md` / `DECISIONS.md`（fee_components）

细节用工具 `read_file`（root=module_doc）读模块 `strategy` 的 `USER_GUIDE.md`（及 API/DECISIONS）；勿双写。
