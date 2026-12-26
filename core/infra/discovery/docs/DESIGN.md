# Discovery — 设计

**模块：** `infra.discovery` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 扫描只走一处

策略、供应商、数据源这些扩展都是「某个目录里符合约定的文件或类」。如果每个业务自己写一遍扫描，目录约定一改就要改多处，缺一个文件时有的模块崩、有的模块跳过。

所以扫描集中在 `Discovery`。找子类和读模块里的常量是两件事，分成两个发现器，避免一个函数里用参数切换语义。见 [DEC-01](./DECISIONS.md)、[DEC-02](./DECISIONS.md)。

过滤规则放在 `DiscoveryConfig` 里，不做成一长串可选参数。这样同一套规则可以测、可以复用。见 [DEC-03](./DECISIONS.md)。

## 缺了就跳过

扩展可以没装，文件也可以写错。扫描遇到预期里可以没有的包，记下来并继续，不让整个程序起不来。调用方拿到空结果再决定怎么提示。见 [DEC-05](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
