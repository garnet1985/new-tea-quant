# Post Process — 架构

**模块：** `modules.post_process` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

## 架构图

`modules.post_process` 负责：
1. 将扫描结果规范为三层出口协议（`Opportunity` / `StrategyScanReport` / `ScanSessionReport`）
2. 发现、校验、执行 userspace **PostProcess**（无序 Component 集合 + 可选 `depends_on`）
策略 Scanner 在 present 阶段通过 `PostProcessDispatcher` 调用本模块门面。

```text
post_process.py (PostProcess Facade)
  ├── build_session_report / validate_session
  ├── list/validate/load adapter
  └── list/validate/load/run PostProcessor
contracts.py
  ├── Opportunity / StrategyScanReport / ScanSessionReport
  └── BaseAdapter
core/
  ├── protocol / session_builder
  ├── adapter_loader / validator
  └── post_processor_loader / validator / executor / topo
```

```mermaid
flowchart LR
  Scanner[strategy Scanner] --> Facade[PostProcess]
  Facade --> Protocol[session report protocol]
  Facade --> Components[Component load]
  Facade --> PP[PostProcess run]
  PP --> Userspace[userspace extensions]
```

## 职责与边界（结论）

**In scope：** 协议、Component / PostProcess 契约与发现执行、userspace 目录约定  
**Out of scope：** 扫描调度、可交易演示协议、具体通知/券商实现；策略 `PostProcessDispatcher` 属 `modules.strategy`

## 主路径

扫描先得到机会。这里把它收成一份会话报告，再跑所有已经打开的处理方案。方案是全局的，不写在策略设置里。

```mermaid
sequenceDiagram
  participant Scan as 策略扫描
  participant PP as PostProcess
  participant Ext as 已启用的方案
  Scan->>PP: 机会列表
  PP->>PP: 收成会话报告
  loop 每个打开的方案
    PP->>Ext: 同一份报告
    opt 写了依赖
      Ext-->>PP: 返回值交给依赖它的步骤
    end
  end
```

没有依赖时，各步骤没有固定先后，也不把上一步的输出当成下一步的输入。界面上「扫描后机会处理」如果看到名为 presenter 的展示步骤跑过，会把多出来的回测列写进这一页。这是写死的特例。

## 相关文档

- [PROTOCOL.md](./PROTOCOL.md)
- [POST_PROCESS.md](./POST_PROCESS.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
