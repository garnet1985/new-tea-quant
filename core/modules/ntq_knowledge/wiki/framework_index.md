---
title: NTQ 框架问题快速索引
aliases:
  - framework index
  - 框架索引
  - 去哪找
  - 怎么实现
summary: 常问「NTQ 里某某怎么算 / 在哪实现」时，先查本表；用户怎么用以 wiki 正文为准。
---

# 框架问题快速索引

给助手与人用的导航表：先匹配关键词，再打开 wiki 正文。实现细节再读对应代码。  
远端会员通道另有可运营的同名索引（官网可改），本文件是开源框架默认副本。

**规则：** 用户怎么用 → wiki 正文（白话）。本表只指路。

## 资金层夏普怎么算

- keywords: 夏普, sharpe, Sortino, 怎么算, 如何计算, 如何实现, 夏普比率
- wiki: wiki/strategy/strategy_portfolio.md
- module: modules.strategy · portfolio 资金模拟
- code: core/modules/strategy/core/engines/portfolio/docs/DAILY_MTM_RISK_RATIOS.md; core/modules/strategy/core/engines/portfolio/report_manager/capital_metrics.py; core/modules/strategy/core/engines/portfolio/simulator.py
- note: 日频盯市；无风险=隔夜 SHIBOR；×√252；整户而非单笔机会

## 怎么读回测报告

- keywords: 读报告, 回测报告, 怎么看, 夏普怎么读, Calmar
- wiki: wiki/strategy/read_backtest_report.md
- module: modules.strategy
- code: core/modules/agent/core/templates/backtest_portfolio.md
- note: 怎么读看本页 wiki；怎么算看组合模拟页。点股票代码可以看 K 线，并按当前列表翻上一只、下一只

## 组合模拟是什么

- keywords: 组合模拟, 投资模拟, portfolio, 第三步, 净值
- wiki: wiki/strategy/strategy_portfolio.md
- module: modules.strategy · portfolio
- code: core/modules/strategy/core/engines/portfolio/simulator.py
- note: 第三步账户层；夏普在资金报告

## 策略钩子怎么写

- keywords: 钩子, hooks, is_opportunity, strategy hooks
- wiki: wiki/strategy/strategy_hooks.md
- module: modules.strategy · userspace hooks
- code: core/modules/strategy/API.md
- note: 买卖信号与机会定义

## 策略 settings 怎么配

- keywords: settings, 止盈止损, goal, stages, 配置
- wiki: wiki/strategy/config_strategy_settings.md
- module: modules.strategy · settings
- code: core/modules/strategy/core/engines/shared/services/strategy_settings/goal_settings.py
- note: 止盈止损见 wiki/goal_management.md

## 策略 settings 某字段 / 手续费在哪

- keywords: fees, settings.fees, 手续费, 印花税, 佣金, fee_components, 费率, settings字段
- wiki: wiki/market_rules.md
- module: modules.market_rules · costs.fee_components（fees 已迁出）
- code: core/modules/strategy/.../execute_fp_whitelist.py; core/modules/market_rules/markets/china_a_stock.json
- note: 先 lookup_settings_field 核验；ignored/unknown 再 search_files root=module_doc，勿堆专用 FAQ

## 怎么看股票行情 / 数据看板

- keywords: 数据看板, dashboard, K线, 看股票, 股票行情, 日K, 周K, 月K, 财报
- wiki: wiki/dashboard.md
- module: modules.dashboard
- code: core/modules/dashboard/dashboard.py; core/bff/APIs/dashboard/routes.py; core/ui/fed/src/pages/dashboardPage/dashboardListPage.js
- note: 工作台高级功能 → 数据看板。只看本机已入库的股票、前复权 K 线和季频财报。默认只列在市，可勾选包含退市，可按市场、板块、类别、地域过滤。打开 K 线后可以按当前列表翻上一只、下一只。K 线标出财报披露日，悬停可看当时核心财报和日频指标

## 当前 NTQ / 模块版本号

- keywords: 版本, version, 0.6, 是不是这个版本, system.json
- wiki: conventions.md（版本规范）
- module: — （工具 `lookup_product_version`）
- code: core/system.json; core/modules/<name>/module_info.yaml
- note: 必须查工具；产品 version 与模块 version 分开说
