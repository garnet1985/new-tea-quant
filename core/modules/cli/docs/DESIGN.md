# CLI — 设计

**模块：** `modules.cli` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 两个入口，一个门面

日常命令和打包、检查代码的命令面对的人不同。短名字已经撞过，例如 `ex` 在用户这边是导出策略。合成一个入口，帮助里会堆上另一批用不到的命令，短名字也分不清。所以保留 `cli.py` 和 `devcli.py`，实现都在这个模块里。见 [DEC-01](./DECISIONS.md)。

对外只导出 `Cli`。参数展开挂在 `Cli.shared`，它是两套入口共用的脚手架，不是第三个产品。见 [DEC-02](./DECISIONS.md)、[DEC-03](./DECISIONS.md)。

用户入口在环境还没好时会自己切进虚拟环境，需要时再走安装。开发入口不做这一步。两套短名字各自一张表，允许同一个短名字意思不同。见 [DEC-05](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
