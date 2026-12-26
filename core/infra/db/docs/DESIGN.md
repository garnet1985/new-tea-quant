# Database — 设计

**模块：** `infra.db` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 三个后端，一个入口

默认用 DuckDB，是三个本机文件，装好就能用，不必先装数据库服务。同一套表也能挂到 PostgreSQL 或 MySQL，给要多进程共用一份库的人。业务代码只经 `Db` 或表模型，不自己挑连接器。换后端时改配置，不改调用。见 [DEC-01](./DECISIONS.md)。

每个后端自己带连接、表操作和写入方式。方言差异如果堆在一层公共管理器里，DuckDB 的特例会把 MySQL 和 PostgreSQL 的路径撑乱。所以三个后端平级，不合成一个「服务器库」包。见 [DEC-07](./DECISIONS.md)、[DEC-08](./DECISIONS.md)。

## 写入先排队

行情和回测会连续写很多行。逐条同步落库会把磁盘打满在往返上。MySQL 和 PostgreSQL 把写入收进批量队列；DuckDB 按数据、标签、策略三个文件各有一条写管道。调用方在要读刚写进去的数之前，先 flush。见 [DEC-04](./DECISIONS.md)、[DEC-06](./DECISIONS.md)。

SQL 仍手写并带参数。不引入一套对象映射，是为了每条语句的耗时和方言还能直接改。见 [DEC-05](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
