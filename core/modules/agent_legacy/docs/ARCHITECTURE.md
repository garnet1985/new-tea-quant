# Agent — 架构

**模块：** `modules.agent_legacy` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

名词与本地/远端边界见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)。  
可复用主链（nav → intent → execution chain）见 [CONCEPTS.md](./CONCEPTS.md)、[DEC-07](./DECISIONS.md)；Memory / Context / Tool 闸见 DEC-08～10。  
状态协议见 [NTQ_REMOTE_PROTOCOL.md](./NTQ_REMOTE_PROTOCOL.md)。

---

## 可复用主链（目标契约）

每次请求：

```text
nav → intent → execution chain → output | nav → …
```

- **nav** = router（level 不同；顶层 `nav/root`，intent 内如 `nav/search`）
- **intent** = 大类动机（代码过渡期仍多见 `action` / `kind`）
- **execution chain** = 用工具做事的一段（可 1…N 工具）
- **大模型**仅在显式 **决策点** 介入；记忆为 SSOT，上下文为投影

运作细节与示例见 [CONCEPTS.md](./CONCEPTS.md)。下文「能力分层」描述组件归属；主链描述「怎么转」。

```mermaid
flowchart LR
  N[nav] --> I[intent]
  I --> C[execution chain]
  C -->|output| O[output]
  C -->|未完成或换路| N
```

---

## 职责与边界（结论）

**App（本地）**

- 选定 Provider（`ntq` 或某一个自备）
- **Navigator（Nav）**：用户 prompt → 有序粗 **intent** 列表（实现字段仍常叫 action；不是 Website 的事）
- 各 **执行器（component）** 接队列；**记忆 / 语气 / 知识 / 回复** 按分层归属，不塞进 Nav

**Website（仅 Provider=ntq）**

- 按 `ntq.phase` / `ntq.intent` **选上游模型与计费**
- **不**替 App 做意图分类

---

## 能力分层（目标结构）

Agent 变大之后，按**能力归属**看，而不是按「谁先被 pipeline 调用」揉成一团。

```mermaid
flowchart TB
  prompt[用户 prompt] --> nav[Nav 主链路]
  nav --> queue[有序 action 列表]
  queue --> ex[执行器 components]

  subgraph shared [共用能力]
    mem[记忆]
    tone[语气]
    ctx[上下文门卫]
  end

  subgraph knowledge [知识库]
    kg[全局 content/global · wiki]
    kc[按 component · specific/…]
  end

  subgraph services [服务]
    reply[回复器 · 拼装 / 模版]
    util[执行器共用 service]
  end

  mem -.-> nav
  mem -.-> ex
  tone -.-> nav
  tone -.-> reply
  ctx -.-> nav
  kg -.-> nav
  kg -.-> ex
  kc -.-> ex
  reply -.-> ex
  util -.-> ex
```

| 层 | 是什么 | 归属 |
|----|--------|------|
| **Nav** | 串起整轮的主链路：入口=用户 prompt，出口=**有执行顺序的 intent 列表**（含本轮 tone 写出）；与 intent 内子 nav 同构 | 主 pipeline，到队列为止；见 [CONCEPTS](./CONCEPTS.md) |
| **记忆 · 语气** | Memory = short / long / Global（见 [CONCEPTS](./CONCEPTS.md)、[DEC-08](./DECISIONS.md)）；语气本轮涂层 | **全局共用**，不是 Nav / 执行器私货 |
| **上下文门卫** | 按决策点组装 Context pack；够用/不够用双分支（[DEC-09](./DECISIONS.md)） | 小特有功能；独立挂入口；Context 不是存储 |
| **执行器** | 按 intent 做事的主组件；目标含私有 nav + execution chain（**chain 必声明 tools**，[DEC-10](./DECISIONS.md)） | Agent **component**；各有执行模版 / chain 图 |
| **知识库** | 说明书、准则、wiki、工具说明 | **两种组织**：全局一份；进入每个 component 一份 |
| **回复器** | 文字拼装、模版套用、present | **服务**（可私有成回复器，或抽成 service） |
| **执行器共用 service** | ask / complete / 工具调用等公用能力 | **service**，挂在执行器之下，不升格成 Nav |

worker 目录名暂保留；**explain 已取代旧 guider**（无别名）。**先按层归位，再分步搬目录；每步改完全部调用方，不留旧路径别名。**

### 现有代码归位

| 目标层 | 现在在哪 | 归位说明 |
|--------|----------|----------|
| **Nav** | `nav/classifier.py` `plan.py` `router.py` `gaps.py`；`content/specific/nav/` | 语义解析与队列。缺口表不交给模型 |
| **Nav 正则兜底（债）** | `nav/patterns.py` | [DEC-11](./DECISIONS.md)：意图靠逻辑+模型；正则仅必不得已，新路径不得加厚 |
| **记忆** | `memory/global_memory.py` `dialogue_memory.py` `task_memory.py` `session_store.py` | 已完成的记忆能力。全局共用，不是 Nav 子目录 |
| **上下文门卫** | `context/memory_gate.py` `context_pack.py` `projection_pack.py`；`content/specific/context/` | 小功能，独立于 Nav 包 |
| **语气** | 只有计划上的 `tone` 字段 | 尚无单独包。Nav 写出，回复器以后消费 |
| **执行器 · redline** | `executor/redline/` | 荐股、代做决策、收益保证：某一类第一次委婉拒绝并引导到回测/扫描；同类再问或找茬则硬拒 |
| **执行器 · advice** | `executor/advice/` | 用户自己的想法：固定邀请收成可回测规则 |
| **执行器 · explain** | `executor/explain/`；`content/specific/explain/` | 含架构问答与找答案循环 |
| **执行器 · work** | `executor/worker/`；`content/specific/worker/` | 现名 worker。Nav 只出 work，不在这里再拆 |
| **执行器 · 固定文案** | `executor/identity` `unknown` `gap` `confirm` `feedback` | identity / feedback / unknown **已收口**；confirm **暂缓**；gap 只在缺口表命中时走 |
| **执行器 · 闲聊** | `executor/chat` | 轻量模型陪聊；可 `web_search`/`read_url`；仅打招呼/无意时点擅长 |
| **知识 · 全局** | `content/global/` `content/ntq_wiki/` | 准则、品牌、wiki |
| **知识 · 按组件** | `content/specific/explain|worker|nav/` | 各执行器 / Nav 自己的说明书 |
| **服务 · 回复** | `reply/present.py` `reply/finalize.py`；`content/templates/` `content/specific/present/` | present 套模版；finalize 多问拼段 / 免责与下一步收口；dispatch 不内嵌拼装 |
| **服务 · 补全 / 工具** | `executor/shared/complete.py` `use_tool.py` `prompt_loader.py`；`tools/`；`provider/` | 执行器共用，不升格成 Nav |
| **宿主** | `pipeline.py` | 门卫 → Nav → `executor/dispatch` 按队列跑 → `reply.present` / `reply.finalize` 收尾 |

### 分步（不兼容）

1. **归位表**（文档）
2. **红线执行在 `executor/redline/`**（原 advice 拒引）。新的 `advice` 是想法邀请，在 `executor/advice/`
3. **`navigator/` 已改名为 `nav/`**（代码包与 `content/specific/nav/`，调用方已改）
4. **`session/` 已拆成 `memory/` 与 `context/`**（调用方已改，无旧路径）
5. **`pipeline` 已按队列分发**。explain / work 仍调用 explain / worker。work 不再拆
6. **present 已收成 `reply/` 服务**（调用方已改，无旧路径）
7. **explain 找答案路径**：wiki（用法可厚 / 契约宜薄）→ 模块文档 → `search_core_code` / `read_core_code`；收尾在 `reply/finalize`
8. **identity / feedback 已收口**；**confirm 暂缓**（开口见 backlog [`OPEN.md`](../../../../docs/backlog/agent_0_6_2/OPEN.md)）。**work lanes 已收口**（闸 / ideate→plan_confirm / 五场景 / handoff 同轮换闸）。**Action 管道**：`dispatch.run_queue` 全队列；E7 正则用户序。**decision 不进 agent**（CLI/UI）

目录归位与本截能力已齐；未竟见 backlog [`INDEX.md`](../../../../docs/backlog/agent_0_6_2/INDEX.md) / [`OPEN.md`](../../../../docs/backlog/agent_0_6_2/OPEN.md)。本分支不借搬目录再升 `module_info`。

**扩展：** 新 intent → 新执行器（含其子 nav + chain）；改粗分流 → 改 `nav/root`；新共用能力 → service。见 [DEC-06](./DECISIONS.md)、[DEC-07](./DECISIONS.md)。主链见 [CONCEPTS.md](./CONCEPTS.md)；顶层 Nav 细流程见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)。

---

## 模块结构图

| 目录 | 受众 | 规则 |
|------|------|------|
| `core/code/` | 程序员 | 全部可执行逻辑；禁止堆大段中文文案 |
| `core/content/` | 非程序员 / 模型 | 仅 md、txt、allowlist；由 code 读取 |
| `evaluate/` | 离线分流评测 | 金标 + harness；**不被** pipeline import。`evaluate.lab` = 本机调试 JSONL（`NTQ_AGENT_LAB`，默认关） |
| `core/code/lab/` | 调试旁路 | `runs.jsonl` 写盘；产品路径不感知 |
| `docs/` | 开发者 | 不注入模型 |

```text
core/modules/agent_legacy/
├── agent.py / contracts.py
├── evaluate/                   # gold_set + harness（evaluate）
├── docs/
└── core/
    ├── code/
    │   ├── pipeline.py / agent_manager.py
    │   ├── nav/ memory/ context/ reply/ provider/ tools/ conf/
    │   └── executor/{shared,redline,advice,identity,chat,unknown,gap,confirm,feedback,explain,worker}/
    └── content/
        ├── global/             # whoiam · responsibility · redlines
        ├── specific/
        │   ├── nav/            # classifier + 固定回复 + 缺口表
        │   ├── explain/
        │   └── worker/
        ├── templates/          # scenario → 呈现骨架；≠ know_how
        ├── specific/present/   # present 阶段 system/user
        └── ntq_wiki/           # wiki 概念 + know_how 操作

本机覆盖（可选）：`userspace/system/agent/` — tools（仅新增）/ templates（md，可覆盖）/ prompts（md，仅追加）。
```

---

## 架构图

```mermaid
flowchart TB
  User[用户话] --> Facade[Agent.run]
  Facade --> Pipe[pipeline]
  Pipe --> Prov[resolve_provider]
  Pipe --> Sess[session_store]
  Pipe --> Gate[memory_gate]
  Pipe --> Nav[nav.route]
  Nav --> Clf[classifier / plan]
  Clf --> Comp[complete_result]
  Comp -->|provider ntq| Member[member_channel]
  Comp -->|自备 provider| AiCh[AiChannel.complete]
  Member --> Http[infra.ai complete_http]
  Nav -->|队列就绪后| Explain[explain]
  Nav -->|队列就绪后 · 暂投影旧管道| Work[worker]
  Guide --> Ask[ask]
  Work --> Ask
  Ask --> Comp
  Work --> Tools[tool_runner]
  Guide --> Reply[reply.present]
  Work --> Reply
  Reply --> Comp
  Prompt[prompt_loader] --> Guide
  Prompt --> Work
  Prompt --> Clf
  Policy[policy_bind] --> Prompt
```

Nav 边界与流程图见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)「Navigator（Nav）范围」。仅 `provider=ntq` 时补全出站走官网。

---

## 数据流（若有）

```mermaid
flowchart LR
  In[用户话 + providerId] --> RP[resolve_provider]
  RP --> Nav[nav.route]
  Nav --> Work[explain / worker 循环]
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

- [概念与运作](./CONCEPTS.md)
- [用户指南](./USER_GUIDE.md)
- [公开 API](../API.md)
- [术语表](../glossary.yaml)
- [决策](./DECISIONS.md)
- [Provider 与 Navigator](./PROVIDER_AND_NAVIGATOR.md)
