# Agent — 架构

**模块：** `modules.agent` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

运作契约见 [CONCEPTS.md](./CONCEPTS.md)。归档实现见 `modules.agent_legacy`。

---

## 目录（按层 · 迁入中）

一级面：`infra`（支撑）· `policy`（硬策略/旋钮）· `nav` · `tools` · `intents`。  
`nav/` 与 `intents/` **同层**：前者只选路，后者只挂 chains / state / classify。  
模块根 `conf/defaults.yaml` 是用户可配默认；**不要**与 `code/policy/` 混淆。

```text
core/modules/agent/
├── agent.py / contracts.py / module_info.yaml / glossary.yaml
├── conf/defaults.yaml       # 模块可配默认（CORE 约定）
├── docs/
├── evaluate/
└── core/
    ├── code/
    │   ├── runtime.py
    │   ├── infra/               # 通用支撑
    │   │   ├── loop/            # Step ABC + runner
    │   │   ├── memory/ · context/
    │   │   ├── present/         # 出站呈现（原 reply/）
    │   │   ├── provider/ · lab/ · userspace/
    │   ├── policy/              # 运行旋钮 + 写路径硬闸（原 code/conf/）
    │   ├── nav/                 # 全部 NavStep（root + 各 intent 子 nav）
    │   │   ├── router.py · classifier.py · root_step.py · …
    │   │   ├── redline.py · search.py · … 
    │   ├── intents/             # 执行包（无 nav.py）
    │   │   └── <intent>/{chains,state,classify?,run?}
    │   ├── tools/
    │   ├── executor/ · pipeline.py · turn_jobs.py   # DEPRECATED：迁入 intents/infra 后删
    └── content/
        ├── global/
        ├── execution/           # intent·chain 文案与 pack
        └── templates/           # present 模版

产品 wiki → modules.ntq_knowledge（独立模块）
```

```mermaid
flowchart TB
  User[用户话] --> RT[runtime]
  RT --> Gate[infra.context.gate]
  Gate --> Loop[infra.loop.runner]
  Loop --> Root[nav/root]
  Root --> IntentPkg[intents/*]
  Loop --> SubNav[nav/redline 等]
  SubNav --> Chain[intents/*/chains]
  Chain --> Tools[tools + tool policy]
  Chain --> Short[infra.memory.short]
  Short --> Loop
  Loop -->|output| Present[infra.present]
  Content[content/execution] -.-> Chain
  Policy[code/policy] -.-> Tools
  Policy -.-> Chain
```

**扩展：** 新粗分流 → `nav/`（root 白名单）；新二级选路 → `nav/<intent>.py`；新执行 → `intents/<intent>/chains/` + `content/execution/<intent>/`。

---

## 相关文档

- [概念与运作](./CONCEPTS.md)
- [决策](./DECISIONS.md)
- [归档实现](../../agent_legacy/docs/ARCHITECTURE.md)
