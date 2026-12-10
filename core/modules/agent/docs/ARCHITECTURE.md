# Agent — 架构

**模块：** `modules.agent` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

运作契约见 [CONCEPTS.md](./CONCEPTS.md)。归档实现见 `modules.agent_legacy`。

---

## 目录（按层）

一级面：`infra`（支撑）· `policy`（硬策略/旋钮）· `nav` · `tools` · `intents`。  
`nav/` 与 `intents/` **同层**：前者只选路，后者只挂 chains / state / classify / prompts。  
模块根 `conf/defaults.yaml` 是用户可配默认；**不要**与 `core/policy/` 混淆。  
产品 wiki → `modules.ntq_knowledge`（独立模块）；执行文案跟功能包走，无单独 `content/`。

```text
core/modules/agent/
├── agent.py / contracts.py / module_info.yaml / glossary.yaml
├── conf/defaults.yaml       # 模块可配默认（CORE 约定）
├── docs/
├── evaluate/
└── core/
    ├── runtime.py
    ├── infra/               # 通用支撑
    │   ├── loop/            # Step ABC + runner
    │   ├── memory/ · context/（含 prompts/）
    │   ├── present/         # 出站呈现 + prompts/
    │   ├── provider/ · lab/ · userspace/
    │   └── llm/             # complete / prompt_loader / turn_context …
    ├── policy/              # 运行旋钮 + 写路径硬闸
    ├── nav/                 # 全部 NavStep + prompts/
    │   ├── router.py · classifier.py · root_step.py · …
    │   ├── redline.py · search.py · …
    ├── intents/             # 执行包（无 nav.py）
    │   ├── work_lanes.py · work/worker_loop.py（LLM 工具环）
    │   └── <intent>/{chains,run,prompts/} …
    ├── tools/
    ├── brand/               # 品牌 / 红线硬准则
    ├── templates/           # present 模版
    └── pipeline.py · turn_jobs.py   # 整轮壳 + 异步 turn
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
  Chain -->|work 确认后| Worker[work/worker_loop]
  Worker --> Tools
  Worker --> LLM[infra.llm]
  Chain --> Short[infra.memory.short]
  Short --> Loop
  Loop -->|output| Present[infra.present]
  Prompts[intents/*/prompts] -.-> Chain
  Policy[policy] -.-> Tools
  Policy -.-> Chain
```

**扩展：** 新粗分流 → `nav/`（root 白名单）；新二级选路 → `nav/<intent>.py`；新执行 → `intents/<intent>/chains/` + `intents/<intent>/prompts/`。

---

## 相关文档

- [概念与运作](./CONCEPTS.md)
- [决策](./DECISIONS.md)
- [归档实现](../../agent_legacy/docs/ARCHITECTURE.md)
