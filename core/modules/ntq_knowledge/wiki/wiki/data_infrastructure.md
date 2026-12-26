---
title: NTQ 的数据基建
aliases:
  - db
  - data manager
  - database
  - 数据库
  - 数据基建
  - 换库
summary: 数据库怎么连、股票数据从哪查；换库只改配置。
---

# 数据基建

两层分工：

| 层 | 职责 |
| --- | --- |
| 数据库 | 连接、schema、建表。不认识股票或策略 |
| 数据访问 | 按领域查数：股票 / 宏观 / 日历 / 指数 |

换库只改配置，代码不动。操作步骤见 [切换数据库](./ops/switch_database.md)。策略钩子里用 `ctx.data.items_with_meta()` 按数据键取数，不要自己连库。

## DuckDB 三个文件

| 域 | 文件 | 内容 |
| --- | --- | --- |
| data | `data.duckdb` | 行情、财务、宏观 |
| tag | `tag.duckdb` | 标签结果 |
| strategy | `strategy.duckdb` | 回测产物 |

默认在 `userspace/system/db/`。MySQL / PostgreSQL 用同一套表结构。`DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD` 可覆盖配置文件。

## 表从哪来

1. `core/tables/`：内置表，必须 `sys_` 前缀
2. `userspace/extension/tables/`，以及已启用自定义模块的 `core/tables/`：自定义表，表名以 `cust_` 开头
3. 每个表目录有 `schema.py`，可选 `model.py`

## 领域查询（框架内部）

数据访问按领域挂服务：股票行情、指数、宏观、交易日历。开发时可以在 `data.json` 里把 `use_sample_stock_list` 设成一个数量，只留一小批股票，少占磁盘、抓得更快。设过之后，更新、扫描和回测都会缩到这批股票上。结果会看起来少了很多股票。要跑全市场时，把这项清空。

想看某只股票的日 K、某段交易日，或股票名单里有哪些行业、地区，用数据契约按名字取，或用 `python cli.py ls stock` 看名单能按哪些条件筛。不要自己连库去改行情。

策略不要直接调数据访问层；数据契约负责按键加载，底层再去查表。

## K线数据缺失怎么排查（症状：机会数永远为 0 / 钩子里字段全是 None）

按顺序查三件事：

1. **先更新数据**：本机行情可能根本没同步到对应时间段。跑 `python cli.py r` 把 K 线等数据更新到最新，再重跑策略。这是最常见的原因。详见 [怎么更新行情](ops/renew_data.md)。
2. **核对 `data_key` 拼写**：settings 里的 `data.base.data_key`（如 `stock.kline.daily`）写错时读到的永远是空，且不报错。
3. **检查 `min_required_records` 是否大于现有数据量**：这个值是「至少要有多少条历史才开算」的门槛；本机数据不够这么多条时，该股会被整体跳过（不算「错」，是保护机制）。调小或补数据。

都查过仍为空：用工具 `preview_data_rows` 直接看该 `data_key` 在目标日期有没有行，一步定位是「没数据」还是「没读到」。
