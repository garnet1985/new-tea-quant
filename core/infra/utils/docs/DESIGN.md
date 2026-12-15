# Utils — 设计

**模块：** `infra.utils` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.2`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 一个门面

日期、类型、文件、数学、Markdown、地区判断、包源、HTTPS 都是无业务状态的原子工具。若每个包各自被深导入，调用方会绑在 `DateUtils` 或 `ssl_context` 的路径上，搬实现就要改遍引用。

对外只留 `Utils`。命名空间按包划分：`date`、`types`、`io`、`math`、`markdown`、`locale`、`pkg`、`net`。原来的 `Utils` 类改名为 `TypeUtils`，挂在 `Utils.types`，避免和门面同名。HTTPS 放在 `Utils.net`，是同一条规则：不让调用方导入 `core/net/ssl_context.py`。见 [DEC-01](./DECISIONS.md)、[DEC-02](./DECISIONS.md)。

这些工具不读用户目录、不算业务默认日期、不排交易日历。那些依赖项目路径或市场规则，放在对应模块里，避免这里变成第二个配置中心。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
