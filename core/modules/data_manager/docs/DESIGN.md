# Data Manager — 设计

**模块：** `modules.data_manager` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 只读已经落下的表

从网上把数据抓进来是数据源的事。策略声明「我要哪一份」是数据契约的事。这里回答的是：表在库里之后，怎么按股票、宏观、日历读出来，并且 DuckDB、MySQL、PostgreSQL 用同一套调用。见 [DEC-01](./DECISIONS.md)。

表定义散在系统目录和 userspace。启动时扫 `schema.py` 登记，调用方不用手写一张总表。系统表强制 `sys_` 前缀，和自己加的表分开，避免名字撞上。见 [DEC-02](./DECISIONS.md)。

领域服务不从包根再导出一套类。要日 K 就走 `DataManager` 上的股票服务。再导出一次，调用方会绕过这一个入口，各写各的连接。见 [DEC-03](./DECISIONS.md)。

## 样本股票只有一份名单

开发时少抓一些股票，是为了省磁盘和时间。名单如果放在数据源里，查询和抓取会对不上：抓的是 300 只，查的却是全市场。所以名单放在这里，抓取只按这份名单过滤。见 [DEC-04](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
