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
summary: 策略 settings SSOT 在模块 strategy 短卡 config_strategy_settings.md。
canonical_docs:
  - strategy:docs/config_strategy_settings.md

---

# 策略 settings 怎么配（助手入口）

**正文 SSOT 在模块，不在本 wiki 复制。**

- 优先：模块 `strategy` 的 `docs/config_strategy_settings.md`
- 模板：`userspace/system/templates/strategies/empty_strategy/settings.py`
- 手续费：模块 `market_rules`（fee_components）
- 目录：`docs/HOW_TO_INDEX.md`

细节用工具 `read_file`（root=module_doc）读上述 path；勿双写。
