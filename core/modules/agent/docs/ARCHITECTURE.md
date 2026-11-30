# Agent — 架构

**模块：** `modules.agent` · **版本：** `0.1.2`

**最低支持核心版本：** `>=0.6.0`

名词与本地/远端边界见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)。  
状态协议见 [NTQ_REMOTE_PROTOCOL.md](./NTQ_REMOTE_PROTOCOL.md)。

---

## 职责与边界（结论）

**App（本地）**

- 选定 Provider（`ntq` 或某一个自备）
- **Navigator：意图分流**（输出 guide / worker / …）——**不是** Website 的事
- 组织 content、流向、本机工具

**Website（仅 Provider=ntq）**

- 按 `ntq.phase` / `ntq.intent` **选上游模型与计费**
- **不**替 App 做意图分类

---

## 模块结构图

| 目录 | 受众 | 规则 |
|------|------|------|
| `core/code/` | 程序员 | 全部可执行逻辑；禁止堆大段中文文案 |
| `core/content/` | 非程序员 / 模型 | 仅 md、txt、allowlist；由 code 读取 |
| `evaluate/` | 离线分流评测 | 金标 + harness；**不被** pipeline import |
| `docs/` | 开发者 | 不注入模型 |

```text
core/modules/agent/
├── agent.py / contracts.py
├── evaluate/                   # gold_set + harness（evaluate）
├── docs/
└── core/
    ├── code/
    │   ├── pipeline.py / agent_manager.py
    │   ├── navigator/ provider/ session/ tools/ conf/
    │   └── executor/{shared,guider,worker}/
    └── content/
        ├── global/             # whoiam · responsibility · redlines
        ├── specific/
        │   ├── navigator/      # classifier + advice replies
        │   ├── guider/
        │   └── worker/
        ├── templates/          # scenario → 呈现骨架；≠ know_how
        ├── specific/present/   # present 阶段 system/user
        └── ntq_wiki/           # wiki 概念 + know_how 操作

用户扩展（可选）：`userspace/extensions/agent/` — tools（仅新增）/ templates（md，可覆盖）/ prompts（md，仅追加）。
```

---

## 架构图

```mermaid
flowchart TB
  User[用户话] --> Facade[Agent.run]
  Facade --> Pipe[pipeline]
  Pipe --> Prov[resolve_provider]
  Pipe --> Sess[session_store]
  Pipe --> Nav[navigator.route]
  Nav --> Clf[classifier]
  Clf --> Comp[complete_result]
  Comp -->|provider ntq| Member[member_channel]
  Comp -->|自备 provider| AiCh[AiChannel.complete]
  Member --> Http[infra.ai complete_http]
  Nav --> Guide[guider]
  Nav --> Work[worker]
  Guide --> Ask[ask]
  Work --> Ask
  Ask --> Comp
  Work --> Tools[tool_runner]
  Nav --> Present[present]
  Present --> Comp
  Prompt[prompt_loader] --> Guide
  Prompt --> Work
  Prompt --> Clf
  Policy[policy_bind] --> Prompt
```

本地负责分流与工具；仅 `provider=ntq` 时补全出站走官网。细节见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)。

---

## 数据流（若有）

```mermaid
flowchart LR
  In[用户话 + providerId] --> RP[resolve_provider]
  RP --> Nav[navigator.route]
  Nav --> Work[guider / worker 循环]
  Work -->|读 content + ask + use_tool| Work
  Work --> Present{命中 present scenario?}
  Present -->|是| Fmt[模版 + complete intent=present]
  Present -->|否| Pass[透传结论]
  Fmt --> Out[Agent.run 结果]
  Pass --> Out
```

`Agent.run` 返回里的 `handoff` / `mode`：`mode` 仅为 UI 简写（`work`⇔进过执行者），**不是**远端 `ntq.phase`。

---

## 依赖（结论）

- `infra.project_context` / `infra.discovery` / `infra.ai`
- `modules.ntq_external`（仅 Provider=`ntq`）
- 工具薄封装还声明依赖：`strategy` / `tag` / `data_manager` / `data_source` / `data_contract` / `series_relation` / `post_process`（经各 Facade，不深导入）

## 相关文档

- [用户指南](./USER_GUIDE.md)
- [公开 API](../API.md)
- [术语表](../glossary.yaml)
- [决策](./DECISIONS.md)
