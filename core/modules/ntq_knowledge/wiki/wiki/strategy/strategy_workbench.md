---
title: 策略工作台
aliases:
  - 工作台
  - workbench
  - 制定策略界面
  - 调参
summary: Web「制定策略」页的日常用法：改 settings 调参看图；改钩子逻辑仍要改磁盘文件。
---

# 策略工作台

**对象：** Web「制定策略」页的日常使用——调参数、看报告、对比版本。改钩子逻辑仍要改磁盘上的 `strategy.py`。

## 路径

1. 顶栏 **制定策略** → 选策略进入
2. 左侧改暴露的 settings 参数；点 **打开文件夹** 直接改 `strategy.py`
3. Stepper 四步：机会盘点 → 价格回测 → 投资模拟 →（可选）决策模拟
4. 点开始模拟会把当前 settings 写回磁盘再跑；指纹变了才开新版本（没变直接复用上次结果）

## 注意

- UI **不能**从模板一键新建策略；新建用 `python cli.py -n my_strategy` 或见 [如何编写策略](./write_strategy.md)
- 扫描读的是磁盘当前 `settings.py`，没有单独的「发布」动作
- Agent 写盘/开跑不依赖本页；本页给人用

报告怎么读见 [怎么读回测报告](./read_backtest_report.md)。
