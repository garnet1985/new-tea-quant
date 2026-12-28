# Project Context — 设计

**模块：** `infra.project_context` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 路径和配置只问一处

项目根、userspace、策略目录、默认配置和用户覆盖，如果各模块自己拼字符串，换一台机器或改一次安装路径就会散。包根只导出 `ProjectContext`，路径、配置、发现都挂在它下面。内部的路径管理和配置管理不对外导出。见 [DEC-01](./DECISIONS.md)。

路径一律返回 `Path`，不返回字符串。Windows、macOS 和带空格、中文的目录由这一个类型处理，调用方不用再拼分隔符。见 [DEC-02](./DECISIONS.md)。

扫目录找文件不放在这里。那是发现模块的事，避免这里变成什么都管的入口。见 [DEC-06](./DECISIONS.md)。

## userspace 不悄悄换地方

查找顺序是环境变量，然后是安装时写下的 `.ntq/userspace-path.json`，最后才是项目里的 `userspace/`。已经写明的路径即使文件夹还不存在，也按这条用。悄悄改回默认路径，会让人以为改动丢了。安装时才检查能不能写。见 [DEC-04](./DECISIONS.md)。

已经对准同一路径时，不再把正在加载的 userspace 包卸掉。只有换到另一个根时才卸。见 [DEC-09](./DECISIONS.md)。

## 缺配置分两种

有的配置可以没有，例如某个模块自己的 json，缺了给空字典，调用方走默认。数据库这类两边都必须有底稿的，缺了就报错，避免带着空配置跑到一半才发现。见 [DEC-03](./DECISIONS.md)。

版本号直接读 `core/system.json`，不再为了读版本去 import 另一个包。见 [DEC-08](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
