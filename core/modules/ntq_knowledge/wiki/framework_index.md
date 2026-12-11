---
title: NTQ 框架问题快速索引
aliases:
  - framework index
  - 框架索引
  - 去哪找
  - 怎么实现
summary: 常问「NTQ 里某某怎么算 / 在哪实现」时，先查本表；单模块细节以模块 USER_GUIDE 为准。
---

# 框架问题快速索引

给助手与人用的**导航表**：先匹配关键词，再打开 wiki 薄入口或直接 `read_file root=module_doc`。  
远端会员通道另有可运营的同名索引（官网可改），本文件是开源框架默认副本。

**规则：** 单模块怎么用 → 模块 `USER_GUIDE.md`；跨模块「为什么」→ `wiki/` 厚叙事；本表只指路，不双写正文。

## 资金层夏普怎么算

- keywords: 夏普, sharpe, Sortino, 怎么算, 如何计算, 如何实现, 夏普比率
- wiki: wiki/strategy/strategy_portfolio.md
- module: modules.strategy · portfolio 资金模拟（USER_GUIDE「资金层夏普怎么算」）
- code: core/modules/strategy/core/engines/portfolio/docs/DAILY_MTM_RISK_RATIOS.md; core/modules/strategy/core/engines/portfolio/report_manager/capital_metrics.py; core/modules/strategy/core/engines/portfolio/simulator.py
- note: 日频盯市；无风险=隔夜 SHIBOR；×√252；整户而非单笔机会

## 怎么读回测报告

- keywords: 读报告, 回测报告, 怎么看, 夏普怎么读, Calmar
- wiki: wiki/strategy/read_backtest_report.md
- module: modules.strategy · USER_GUIDE「怎么读回测报告」
- code: core/modules/agent/core/templates/backtest_portfolio.md
- note: 「怎么读」看模块 USER_GUIDE；「怎么算」看资金层夏普专节

## 组合模拟是什么

- keywords: 组合模拟, 投资模拟, portfolio, 第三步, 净值
- wiki: wiki/strategy/strategy_portfolio.md
- module: modules.strategy · portfolio
- code: core/modules/strategy/core/engines/portfolio/simulator.py
- note: 第三步账户层；夏普在资金报告

## 策略钩子怎么写

- keywords: 钩子, hooks, is_opportunity, strategy hooks
- wiki: wiki/strategy/strategy_hooks.md
- module: modules.strategy · userspace hooks（USER_GUIDE）
- code: core/modules/strategy/docs/USER_GUIDE.md; core/modules/strategy/API.md
- note: 买卖信号与机会定义

## 策略 settings 怎么配

- keywords: settings, 止盈止损, goal, stages, 配置
- wiki: wiki/strategy/config_strategy_settings.md
- module: modules.strategy · settings（USER_GUIDE）
- code: core/modules/strategy/docs/USER_GUIDE.md
- note: 配置字段与 goal 纪律

## 策略 settings 某字段 / 手续费在哪

- keywords: fees, settings.fees, 手续费, 印花税, 佣金, fee_components, 费率, settings字段
- wiki: wiki/market_rules.md
- module: modules.market_rules · costs.fee_components（fees 已迁出）
- code: core/modules/strategy/.../execute_fp_whitelist.py; core/modules/market_rules/docs/USER_GUIDE.md
- note: 先 lookup_settings_field 核验；ignored/unknown 再 search_files root=module_doc，勿堆专用 FAQ

## 当前 NTQ / 模块版本号

- keywords: 版本, version, 0.6, 是不是这个版本, system.json
- wiki: conventions.md（版本规范）
- module: — （工具 `lookup_product_version`）
- code: core/system.json; core/modules/<name>/module_info.yaml
- note: 必须查工具；产品 version 与模块 version 分开说
