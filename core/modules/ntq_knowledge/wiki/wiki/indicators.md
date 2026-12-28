---
title: 使用指标
aliases:
  - 指标
  - indicator
  - indicators
  - SMA
  - MACD
summary: 在策略设置里声明指标，钩子里读字段。字段名和空值见策略里怎么用指标。
---

# 使用指标

在策略 `settings` 的 `data.base.indicators` 里声明，回测时写到每根 K 线上。钩子只读这些字段。

怎么声明、字段叫什么、前面几天为什么是空的，以及一条可以照着写的 MACD 例子，见 [策略里怎么用指标](./strategy/indicators.md)。看本机有哪些指标名：`python cli.py ls indicators`。
