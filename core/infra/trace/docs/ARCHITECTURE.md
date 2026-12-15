# Trace — 架构

**模块：** `infra.trace` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

使用统计上报（opt-in）。同意、配置解析、事件构建、POST / 本地队列、后台 drain 均在本模块；官网 ingest URL 由 `modules.ntq_external` 调用 `TraceEndpointService.register` 登记，trace **不** import modules。

---

## 职责与边界（结论）

**负责**

- 用户同意读写（`trace_consent.json` + 环境变量覆盖）
- 事件脱敏、附带匿名机器规格、installation_id
- 立即 POST（`track`）与本地队列（`queue` / `send` / BFF drain）
- 安装类事件（`track_setup`）在发送端声明可跳过使用统计同意时上报

**不负责**

- 官网地址常量（`ntq_external` 登记；未登记则无默认 URL）
- 应用内软反馈（`ntq_external.feedback`）
- UI 请求排障用 `traceId`

**依赖方向**

- 允许：`infra.project_context`、`infra.machine_capacity`
- 禁止：本模块不 import `core.modules`（登记由模块侧调用 `TraceEndpointService.register`）

---

## 模块结构图

```text
core/infra/trace/
├── trace.py                 # Facade Trace（static）
├── contracts.py             # TraceEvent / TraceConfig / TraceConsent / SendBudget
├── core/
│   ├── defaults.py          # TraceDefaults（tunables；无 ingest URL）
│   ├── namespaces.py        # config / consent 命名空间
│   └── services/            # *Service 静态实现
├── __test__/                # test_api + TEST_CASES
└── docs/
```

---

## 架构图

```mermaid
flowchart TB
  subgraph callers [调用方]
    CLI[BFF / CLI / Setup]
    Ext[modules.ntq_external]
  end

  subgraph facade [trace.py]
    T[Trace]
    CFG[config / consent]
  end

  subgraph core [core/services]
    EP[endpoint_service]
    CFGS[config_service]
    TRK[track_service]
    SND[send_service]
    DRN[drain_service]
    Q[queue_service]
    CL[client_service]
  end

  Ext -->|register URL| EP
  CLI --> T
  T --> CFG
  T --> TRK
  TRK --> CFGS
  CFGS --> EP
  TRK -->|POST ok| CL
  TRK -->|POST fail| Q
  T --> SND
  SND --> Q
  SND --> CL
  T --> DRN
  DRN --> SND
```

---

## 主路径

普通事件先看是否同意。没同意就不发。同意之后立刻发送；发不出去就留在本机队列，之后再按预算补发。

```mermaid
sequenceDiagram
  participant Caller
  participant Trace
  participant Site as 已登记地址
  participant Queue as 本地队列
  Caller->>Trace: track
  alt 未同意或被环境变量关掉
    Trace-->>Caller: 不发送
  else 已同意
    Trace->>Trace: 去掉路径和凭据
    Trace->>Site: POST
    alt 发送成功
      Site-->>Trace: 完成
    else 发送失败
      Trace->>Queue: 留下，稍后补发
    end
  end
```

上报地址不写在本模块里。官网模块启动时登记；没登记就没有默认地址，事件不会发出去。环境变量和 `userspace/system/config/trace.json` 可以盖过已登记的地址。

---

## 相关文档

- [公开 API](../API.md)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)