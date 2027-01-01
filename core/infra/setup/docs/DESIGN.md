# Setup — 设计

**模块：** `infra.setup` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 安装不依赖命令行

第一次跑的时候，虚拟环境和命令行都还没有。安装必须能从 `install.py` 或启动器直接走完，所以安装逻辑只写在这里，命令行只做调用。升级是另一件事，不放在安装步骤里。见 [DEC-01](./DECISIONS.md)。

命令行和界面向导必须看见同一份「装好了」。完成标记写在 `.ntq/setup-runtime.json` 的 `isReady`。两头各记一份，刷新向导时会和命令行对不上。见 [DEC-02](./DECISIONS.md)。

## 官网和导表从入口接进来

安装可以在没有官网模块、没有数据管理模块的情况下跑目录和依赖。演示包如果本地没有，才需要有人提供下载；往库里导表，才需要有人提供数据库会话。这两处由 `install.py`、命令行或界面对接进来，本模块不直接依赖那两个业务包。没接上时，对应步骤报错，其它步骤继续。见 [DEC-06](./DECISIONS.md)、[DEC-07](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
