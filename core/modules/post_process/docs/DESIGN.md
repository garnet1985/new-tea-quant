# Post Process — 设计

**模块：** `modules.post_process` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。出口字段见 [PROTOCOL.md](./PROTOCOL.md)。

---

## 扫完怎么处理，不写进策略

发消息、展示、模拟下单，是扫完之后的事。如果写进每个策略的设置，换一个通知方式就要改所有策略。所以方案是全局开关：打开了，每个策略扫完都会跑。见 [DEC-04](./DECISIONS.md)。

这些步骤默认没有顺序。上一步的输出不自动变成下一步的输入，避免被当成一条流水线。只有声明了依赖，才把那一步的返回值交过去。见 [DEC-02](./DECISIONS.md)。

一次扫描里可以有多个策略。每个策略一份报告，再装进同一次会话，而不是把所有机会摊成一张表。见 [DEC-03](./DECISIONS.md)。

扫描页上多出来的回测列，目前只认名叫 presenter 的那一步。再出现第二种会改页面的步骤时，再做成通用约定，现在不为一种展示去造一套模板引擎。见 [DEC-05](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
