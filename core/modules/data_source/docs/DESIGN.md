# Data Source — 设计

**模块：** `modules.data_source` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 新来源只加配置，不改调度

股票列表、日 K、宏观要按顺序抓，后面的依赖前面的结果。如果每加一个网站就改主流程，调度和网站细节会缠在一起。清单放在 userspace，这里只负责发现、按依赖排队、再落表。见 [DEC-02](./DECISIONS.md)、[DEC-03](./DECISIONS.md)、[DEC-04](./DECISIONS.md)。

字段以数据库里那张表为准。抓取结果再维护一份字段表，两边会慢慢对不上。见 [DEC-01](./DECISIONS.md)。

要保留哪些股票，由数据管理决定。抓取如果自己再存一份名单，开发和正式跑会各看各的。见 [DEC-07](./DECISIONS.md)。

## 官网同步和自己抓取是两套配置

本机默认从官网把已经整理好的数据同步下来。中转站自己向数据网站抓，是另一套处理，打成包部署时会盖住同一目录里的清单。两套不是「一个旧、一个新」，不要在日常机器上互相覆盖。见 [DEC-08](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
