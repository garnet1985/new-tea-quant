# Agent — 架构

**模块：** `modules.agent` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

运作契约见 [CONCEPTS.md](./CONCEPTS.md)。归档实现见 `modules.agent_legacy`。

---

## 目录（按能力归属 · 迁入中）

```text
core/modules/agent/
├── agent.py / contracts.py / module_info.yaml / glossary.yaml
├── docs/                 # CONCEPTS · ARCHITECTURE · DECISIONS · USER_GUIDE
├── evaluate/             # 离线评测（不进 pipeline）
└── core/
    ├── code/
    │   ├── runtime.py          # 宿主：tools 已接；loop 待流程图
    │   ├── loop/               # nav↔intent↔chain 同构循环（骨架）
    │   ├── nav/                # 顶层 root（已从 legacy 迁入，布局同原 nav/）
    │   ├── intents/            # 每个 intent 一包：nav + chains + state（待画图迁入）
    │   │   ├── search/ · explain/ · work/ · …
    │   ├── memory/ · context/  # 已迁支撑件；short/long 契约见 CONCEPTS
    │   ├── tools/              # 已从 legacy 整包迁入（暂不整改冗余）
    │   ├── provider/ · reply/ · conf/ · executor/…
    └── content/
        ├── global/ · templates/ · specific/nav|present/…
        └── ntq_wiki/           # 按需再迁
```

```mermaid
flowchart TB
  User[用户话] --> RT[runtime]
  RT --> Gate[context.gate]
  Gate --> Loop[loop.runner]
  Loop --> Root[nav 顶层]
  Root --> Intent[intents/*]
  Intent --> SubNav[intent.nav]
  SubNav --> Chain[chains/*]
  Chain --> Tools[tools + policy]
  Chain --> Short[memory.short]
  Short --> Loop
  Loop -->|output| Reply[reply]
  Long[memory.long] -.-> Gate
  Global[memory.global] -.-> Gate
```

**现状：** `nav/`（root）与 `tools/` 已可用；`Agent.run` 仍未接 loop，产品走 `agent_legacy`。其余 intent 按流程图逐个迁。

**扩展：** 新 intent → `intents/<name>/`；新 chain → `chains/` + TOOL_POLICY；改粗分流 → `nav/`。

---

## 相关文档

- [概念与运作](./CONCEPTS.md)
- [决策](./DECISIONS.md)
- [归档实现](../../agent_legacy/docs/ARCHITECTURE.md)
