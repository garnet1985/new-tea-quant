# Trace — 决策

**模块：** `infra.trace` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01：隐私、入口与发送策略

| 决策 | 选择 | 理由 |
|------|------|------|
| 入口 | 仅静态 Facade | 无需实例化 |
| 默认开关 | opt-in，默认关 | 隐私；同意存 userspace prefs |
| 默认 URL | `ntq_external` 登记 | trace 不内置官网地址；未登记则不发送 |
| 覆盖 | env > `trace.json` > 登记 URL > tunables defaults | 运维可改目标站 |
| track | 立刻 POST；失败入队 | 短进程也能尽量送达 |
| queue | 只写本地队列 | 非阻塞批量 |
| send | 按预算发送队列 | 主动推送 / 退出收尾 |
| 体字段 | 脱敏 | 禁止路径/token |
| 公开稳定性 | 最高 `beta` | core `0.x` |

## DEC-02：发送端登记与依赖方向

**是什么：** 发送端 URL 经 `Trace.register_endpoint` 登记；`modules.ntq_external.track.register_trace_endpoint` 只调门面。trace 内不 lazy-import `ntq_external`。

**为什么选它：** 符合 infra 不引用 modules；「模块不在则不发送」保持为显式契约；官网层不深导入 `TraceEndpointService`。

**放弃了什么：** 在 `Trace.config.load` 内自动拉起 `ntq_external`（隐式耦合、反向依赖）。

**影响：** BFF `create_app` / 用户 CLI 入口须 `import userspace.modules.ntq_external`（或 `register_trace_endpoint`）并 `Trace.start_background_drain`；`SetupTrace` 只发事件，不负责登记。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)