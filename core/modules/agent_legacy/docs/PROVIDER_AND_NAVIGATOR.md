# Provider、Navigator 与本地/远端职责

**模块：** `modules.agent_legacy` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

**状态：** 产品约定（名词与边界以此为准）

---

## 一句话

| 侧 | 重心 |
|----|------|
| **本地 App** | 组织信息（context）、跑流程、执行本机工具 |
| **远端 Website（仅 ntq）** | 调度用哪个大模型、计量与消耗 |

本地**不**为 `ntq` 挑选 DeepSeek / 智谱等具体模型；App 甚至不必知道 ntq 背后用了几个模型。

---

## 统一名词

可复用主链（各 level 通用）见 [CONCEPTS.md](./CONCEPTS.md)、[DEC-07](./DECISIONS.md)：`nav → intent → execution chain → output | nav → …`。本节侧重 **Provider** 与 **顶层 Nav** 边界。

| 名词 | 含义 | 不要叫成 |
|------|------|----------|
| **Provider** | 用户选定的一路 AI 出入口。二选一：`ntq`（产品默认）或用户自备供应商之一（只能选 1 个） | 「通道里再拆三个 provider」 |
| **nav**（= router） | 在候选里选下一个 **intent**。顶层即 **Navigator**：读记忆 →（必要时先管控）→ 产出 `tone` + 有序 intent 队列。**到队列就绪为止。** Intent 内子 nav（如 `nav/search`）同构，不另造 `sub_router`。Website 的 `phase=navigate` **只选分流模型** | 「分流在远端做完」「Nav 里跑 execution chain」「凡 nav 必进大模型」 |
| **intent** | 大类动机；挂一套 execution chain。实现/评测过渡期字段常仍叫 `action` / `kind` | 与单次工具调用、计费档混称 |
| **execution chain** | 用工具做事的一段（可 1…N 工具）；属 intent 私有，**不在**顶层 Nav scope | Navigator |
| **Action 管道**（过渡名） | 顶层 Nav **之后**按队列执行各 intent 的执行器入口；目标结构见 CONCEPTS | Navigator |
| **Memory** | SSOT：`short`（bubble 执行态 / visited / 断点）· `long`（近任务摘要）· `Global`（preferences） | 与 Context 当成两套真源；用 long 防环 |
| **ShortMemory / LongMemory** | 见 [CONCEPTS](./CONCEPTS.md)、[DEC-08](./DECISIONS.md) | 把 bubble 工具全文塞进 long |
| **Context** | 本轮投影给模型的材料：记忆切片、用户话、工具摘要、准则等 | 第二套持久真源 |

**Provider 与「选哪路出站」一一对应**：选了 `ntq` 就全程打官网会员通道；选了 `openai` 就全程打该本机供应商。本地准则是 **一个 Provider 干到底**。

---

## 两种 Provider（本地可见的全部）

```mermaid
flowchart TB
  Ntq["Provider = ntq<br/>唯一出入口 → Website"]
  User["Provider = 用户自备 ×1<br/>唯一出入口 → 该供应商 API"]
  Flow[同一套 Agent 流程<br/>组 context → Navigator → 流向 → 工具]
  Ntq --> Flow
  User --> Flow
```

| | **ntq** | **用户自备** |
|--|---------|--------------|
| 出站 | 会员凭证 → Website | 用户 API Key → 该供应商 |
| 谁选模型 | **仅 Website** 调度（分流用谁、问答用谁、写代码用谁） | 就是用户选的那一个模型/供应商 |
| App 是否知道背后几个模型 | **否**（不感知、不配置 DS/GLM 清单） | 不涉及多模型调度 |
| 计费 | Website / 猫粮等（远端） | 用户与供应商之间；不计 NTQ 猫粮 |

开发用本机多 key 调试（若仍存在）属于 **用户自备** 变体，**不是** ntq Provider 的内部组成。

---

## Navigator（Nav）范围

**Nav 核心 = 语义解析 → 大类队列就绪。** 不拥有记忆与语气；不做各 action 的执行模版。

```mermaid
flowchart TD
    user[用户本轮输入]

    subgraph global [全局 · 非 Nav 资产]
      mem[(记忆)]
      tone[语气 · 本轮涂层]
    end

    subgraph ctx [上下文门卫 · 小功能]
      gate{本轮投影够用?}
      ctrl[管控轮]
    end

    subgraph nav [Nav]
      parse[语义解析 · 决策模型一次]
      queue["大类队列 items<br/>按用户出现顺序<br/>每项: i · text · intent（字段名 action）"]
    end

    user --> gate
    mem --> gate
    gate -->|不够| ctrl
    ctrl --> mem
    ctrl --> parse
    gate -->|够| parse
    mem -->|读投影| parse
    parse -->|写出| tone
    parse --> queue
    queue --> ready[队列就绪 · 交给 Action 管道]
    tone -.->|拼装时用| ready
```

| 层 | 是什么 | 归属 |
|----|--------|------|
| **记忆** | short / long / Global（对话态过渡期仍在）；读写与投影 | **全局 SSOT**。Nav 与各执行器都读；见 [CONCEPTS](./CONCEPTS.md) Memory 节 |
| **语气** | 本轮一个涂层，只影响措辞 | **全局（本轮）**。由 Nav 解析写出，拼装与各管道共用；不是 Nav 子模块 |
| **上下文门卫** | 投影够不够用；不够则管控（压缩/归档/忘掉旧摘录） | **小特有功能**。可独立（推荐，挂在 pipeline 入口）；也可由 Nav 调用。Context = 投影，不是第二真源 |
| **Nav** | 决策点：拆问、选 intent、写出 tone；排出 `items` | **仅此**。计划形状仍 `{tone, items:[{i,text,action}]}`（字段名过渡） |

粗 **intent**（实现字段常仍叫 action）：`identity` · `redline` · `advice` · `explain` · `work` · `feedback` · `chat` · `confirm` · `unknown`（目标还将拆出 `search` 等，见 [CONCEPTS](./CONCEPTS.md)）。`chat` = 闲聊（轻量模型；可 `web_search`/`read_url`；仅打招呼时点擅长）；`unknown` = 完全听不懂。`gap` 不由模型给出，只在 `content/specific/nav/gaps.md` 命中时由程序改写。`continues` 是续接标记，不是 intent。不在顶层 Nav 里再拆 work；intent 内子 nav / execution chain 另见 CONCEPTS。

**固定文案收口：** `identity`（`whoiam` intro）与 `feedback`（记官网 / 本地收下）已收。**`confirm` 暂缓**：属缺槽中间态，分类器暂勿标注；用法另定（见 backlog）。

**明确不在 Nav：** 各 action 执行模版、`work` 任务分析、工具环、「足够输出？」、回复模版拼装。

实现：Nav → `nav/classifier.py`、`plan.py`、`gaps.py`、`content/specific/nav/classifier.md`；门卫 → `context/memory_gate.py`（现挂 pipeline，独立于 Nav 包）。  
**Intent 执行**（顶层 Nav 外；过渡名 Action 管道）：`executor/dispatch.run_queue` 按 plan **全队列**依次执行，再 `merge_queue_replies`。意图判定纪律见 [DEC-11](./DECISIONS.md)（逻辑+模型；正则仅不得已）。现存正则弱兜底按用户话首次命中位置排序（同跨度闸门压 work）= 债，新路径不得加厚。`work` 仍是一个 intent；其内子 nav / lane 二次分流见 [CONCEPTS](./CONCEPTS.md)。大模型仅显式决策点介入（[DEC-07](./DECISIONS.md)）。

---

## 同一套 Agent 流程

无论哪个 Provider：

1. **上下文门卫**（全局小功能，现挂 pipeline）— 够用→业务；不够用→先管控再业务
2. **Navigator** — 读记忆投影 → 语义解析 → 写出本轮 tone + 大类队列
3. **按队列进各 Action 管道**（不在 Nav；固定文案 / explain / work…；拼装时用全局 tone）
4. **本机执行工具**（写策略、回测、读报告等），结果再拼回 context（工具环主动清扫旧结果）

差别只在：**每一步需要模型补全时，请求打到当前选定的那一个 Provider 出入口**。

### Context 分层（App 编排）

目标契约（投影配方、按决策点 pack）见 [CONCEPTS.md](./CONCEPTS.md) Context 节、[DEC-09](./DECISIONS.md)。下表为现实现层，向 short/long slice 对齐中：

| 层 | 内容 | 策略 | 目标槽 |
|----|------|------|--------|
| A 固定 | role system、session preamble、结构化投影 | Global→对话态→Task→Recent；按车道硬顶从后往前砍 | role · global_slice · short_slice · long_slice |
| B 摘要 | compact_summary / Task.working_digest | 门卫不够用时管控轮写入；有摘要则不再堆更早抽取 | long_slice |
| C 近期 | 最近若干轮原文 | verbatim（窄车道更少） | long_slice（宜消化进摘要） |
| D 工作集 | 本轮用户句 + 工具往返 | 只留最近 K 对工具；大结果截断 | working（当前 hop） |

**门卫双分支：** 够用→业务轮；不够用→先 compact/归档再业务。  
**模型窗口 SSOT：** `conf.MODEL_CONTEXT_WINDOW_TOKENS`（flash≈1M、glm-4-flash≈128K）；投影预算由窗口×fraction 推导，不每轮探测 API；份额按决策点类型分配。  
实现：`context/memory_gate.py`、`projection_pack.py`、`context_pack.py`；记忆本体见 Memory short/long/Global（`memory/task_memory.py` 过渡）。

- 用户自备：Navigator 与各流向的补全 = 同一供应商。  
- ntq：每次补全仍只调 `provider_id=ntq`；Website 在远端决定本次用哪颗模型、如何计费。

---

## 本地 vs 远端

```text
App（重信息与流程）              Website（重调度与消耗）
─────────────────              ─────────────────────
选 Provider                    （仅 ntq）收请求
拼 messages / context          选模型（如分流 DS、问答 GLM…）
Navigator 协议与金标（产品语义）  执行推理、计量猫粮
跑流向状态机                   返回文本 / 结构化结果
执行本机工具、写 userspace       签发 Agent 产品 policy（会员）
```

**App 负责：** 信息齐不齐、流程对不对、工具安不安全。  
**Website 负责：** 算力落在哪颗模型、花多少钱、内部 fallback；会员态下签发不可篡改的 Agent 准则。

### 框架态 vs 产品态（准则）

| 状态 | 判定 | 准则来源 |
|------|------|----------|
| **框架态** | 未走官网大脑（无会员 / 自备 Key） | 本地 `content/global/*.md`（可改；开源自担） |
| **产品态** | `Provider=ntq`（会员凭证打官网补全） | **官网在 `chat/completions` 服务端强制注入** `ntq_ai.agent_policy`；客户端无法剥除 |

硬条件挂在**远端请求链**上，不依赖本机先拉 `/agent/policy`。单独的 policy GET 仅供检查/可选同步；本机改代码绕过拉包**不会**去掉官网注入。自备 Key 不经官网，只受本地弱法约束。

### 框架问答索引（本地 wiki + 远端快表）

| 层 | 位置 | 作用 |
|----|------|------|
| **Wiki 正文** | 本机 `content/ntq_wiki/`（含 `framework_index.md`、`know_how/how_sharpe_is_calculated.md` 等） | 说明书与公式细节；开源默认可搜 |
| **远端快表** | 官网 `ntq_ai.framework_index` → `GET .../agent/framework-index` | 可运营关键词 → wiki/代码落点；随 prompt-track 增补，不必发 App |
| **工具** | `lookup_framework_index` | 有凭证优先远端；否则本地 md；再 `search_wiki` 打开 wiki |

---

## 明确不做（本地）

- 不为 `ntq` 维护「router=deepseek / ask=zhipu」一类**本地模型挑选表**
- 不在 App 内根据流向把 ntq 请求拆到多个本机供应商
- 不把计费档名字（Website 内部 lane `ask`/`work`）当成 Provider 或流向名词

远端只认 `ntq.phase` / `ntq.intent`；内部 lane 与猫粮钱包是 Website 实现细节，不是第二种 Provider。

---

## 实现入口

- Provider：`core/code/provider/`（`resolve_provider`）
- Navigator：`core/code/nav/`
- 流程：`Agent.run` → `code/pipeline.py`（全程同一 `provider.id`）
- 出站：`executor/shared/complete.complete_result` — `ntq` → `ntq_external.member_channel.complete`（底层 `infra.ai.complete_http`）；自备 → `infra.ai.AiChannel.complete`；`web_search` 会员知识简报亦走 `member_channel.complete`
- 会员 ntq / 产品准则：`ntq_external`（Website；`ai.agent_policy.resolve_agent_policy`）
- **远端状态协议：** [NTQ_REMOTE_PROTOCOL.md](./NTQ_REMOTE_PROTOCOL.md)（`ntq.phase` / `ntq.intent`）
