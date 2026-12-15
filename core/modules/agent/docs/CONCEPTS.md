# Agent — 概念与运作

**模块：** `modules.agent` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

本文是 **nav / intent / execution chain**、**Memory**、**Context**、**Tool 边界** 与 **意图判定纪律** 的运作 SSOT。词义见 [glossary.yaml](../glossary.yaml)；能力分层见 [ARCHITECTURE.md](./ARCHITECTURE.md)；Provider / 顶层 Nav 边界见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)；拍板见 [DEC-07](./DECISIONS.md)～[DEC-11](./DECISIONS.md)。

> **实现注：** 代码与评测里仍大量使用 `action` / `kinds`；目标名词是 **intent**。文档与新代码优先用 intent；旧名视为同义过渡，不另留兼容垫片。

---

## 统一命名

| 名 | 是什么 | 上下游 |
|----|--------|--------|
| **nav**（= **router**，仅 level 不同） | 在当前候选里选出下一个 **intent** | → intent |
| **intent** | 大类动机；挂一套可走的 **execution chain** | ← nav → chain |
| **execution chain** | 用工具做事的一段（可一次 1…N 工具） | → 结果回写 → **output** 或再进 **nav** |

**`nav/root` 产出的 intent（现行白名单）：**  
`identity` · `redline` · `advice` · `explain` · `search` · `work` · `resume` · `feedback` · `chat` · `unknown`。  
`continues` / `gap` 不是 intent。**`confirm` / `challenge` 都不是 root intent**：澄清/认计划/对上一答质疑 = 各 intent **子 nav 私有**（如 `resume/ask_clarify`、work 计划确认、交付后的 challenge 支路）；总门勿标。模型若误标，程序改写到上列 intent 或挂到上一答所属 intent。  
`search` = 找答案呈现；`resume` = 只表延续、无新信息时接上文未完成 action（找不到再问）；说明书理解仍走 `explain`；动手做事走 `work`。

**`redline` 二级（已判定红线之后）：**  
- **A** 有意识要推荐 → `guide_a`（拒+想策略）；**仅 A 计数**，同 session **≥2 次 A → `hard_refuse`**  
- **B** 无意识/其他帮助 → `guide_b`（拒+正确问法），**沾 B 则 `a_count` 清零**  
- **insist** → 直接硬拒；合法非红线动机可 `clear_a_count` 开闸  

**`advice`（已判定策略建议）：**  
`local_scan`（了解本地）→ `decide_search`（rule）→ 否：`reply` 邀请验证/扫描；是：`call search` 接回 `advice/reply`。无「其他建议」分支。  

**`explain`（已判定解释；读类都在此，不进 work）：**  
`nav/explain` →  
- **external（app 外）** → **call** `search`（兜底）接回 `reply`  
- **concept（概念/原理合并）** → gather wiki/kb → 够：`reply`；不够：**call** `search` 接回 `reply`  
- **report（报告解读）** → gather 文档+报告 → 够或 **call** `search` 接回 → **引导模版** → `reply`  
- **code（代码解读）** → gather 模块/API 文档 + 调用链（**core 只读**；userspace 可读，写盘仍走 work）→ 够：`reply`；不够：**call** `search` 接回 `reply`  

与 work 的桥：explain **不写盘**；收尾可问是否改/重跑，用户应了再进 work（`continues`）。  
门禁：有明确动手（写/改/跑/扫/对照/更新）→ **work**；只求读懂 → **explain**；分不清 → **偏 explain**。

**`work`（已判定做事）：** 唯一 root；下面全是子 nav / chain（**不是**再开 data/tag 总门）。  
`nav/work` →  

| 一级 | 二级 / 主链 | 要点 |
|------|-------------|------|
| **扫描** | 依赖齐全? → 否：**work 内**借数据/更新（continue + `return_to`，非 root call）→ 执行 → **present 交付** | 深读报告下一轮 → explain/report |
| **策略** | **制定**：计划 ⇄ 确认 ⇄ 调整 → 执行。`stage` 为 written / validated / reported 且已有 strategy key：改条件走封闭链（程序预加载规则，一次决策只出 patch 或一句追问，然后程序 validate 并 start），不进开放 worker。作业 running 时不改文件。**改进**：未执行完仍进 worker（归因/滚动）；已执行则同一条封闭链。空 key 不开作业。入口由模型选，不靠口语句式正则改写 | 解读/评估不进策略 nav |
| **标签** | **新**：计划 → 确认（否→调整）→ 执行；**更新**：需要? → 否：已最新；是 → 执行 | 被策略借来时带着因子，少重复确认 |
| **数据** | **更新**：需要? → 权限? → 执行 / 会员\|自定义；**查找**：本地有? → 汇报 / 无则 **handoff search**（仅外网事实）；**契约**：问询缺槽 → 执行 → 汇报 | 扫描缺数只借「更新」 |
| **分析** | 数据关联：问询缺失 → 执行 → 汇报 | ≈ series_relation |
| **后处理** | **新 adapter**：写代码\|调试（userspace）；**新编排**：计划 → **确认** → 执行 | 可读可 **call explain/code**，写在本箱 |
| **通用** | 启停 / 导入导出 → 执行 | 直线 |

私有确认 = `blocked_confirm` / suspend，不是总门 confirm。中断 → `task_down` + `resume_next`（如 `work/scan`）。

**`search`（已判定找答案）：**  
`nav/search` → **in_app**：`local_lookup` → 够？`reply` : `web_search` → `reply`；**out_of_app**：直接 `web_search` → `reply`。  

**`resume`（已判定继续）：** 用户只表延续、无新任务信息 → 接 **上文/当前 task 里未完成的 action**。读 **short + task**。nav 优先级：① 中断/失败可续 → 信息够？**handoff** 断点 : 有 short 目标？**重启 handoff** : **道歉问下一步**；② 计划下一步 → **handoff**；③ **找不到可续 action** → 私有 `ask_clarify`（跨轮，最多 N 次）→ 够则 handoff / 否则道歉。  
**task down** = 未 `done`/`cancelled` 但执行已退出且未交付该交的 output → 状态 `interrupted`|`failed` + `interrupt_reason` + `resume_intent`/`resume_next`。  

**`feedback`：** nav 读 root `tone`（frustrated/impatient 或话里火大 → 安抚，否则感谢）→ 固定文案；**异步**记官网（失败用 `*_kept`）。  

**`chat`：** 连续闲聊或首次且有明确话题 → **陪聊**；首次寒暄/无话题 → 闲聊一句并 **导回 NTQ**。  

**`unknown`：** 总门兜底（无法归入上列）→ 固定回复：说明不理解并请换说法。无子 nav、无工具、无 LLM。  

**知识语料：** 产品 wiki / framework_index 在 **`modules.ntq_knowledge`**（语料+检索同模块）。agent 工具 `search_knowledge`（scope=wiki|index|all）；模块契约 / 核心源码经 `list_dir` / `search_files` / `read_file` 的 `root=module_doc|core` 分支。

**策略工具：** 写作 `strategy_ops`（action=create|write|validate|enable|patch|write_rolling|validate_rolling）；作业 `start_strategy_job`（job=…）；报告 `read_report`（kind=…）。

**标签工具：** `tag_ops`（action=create|write|validate|enable|start）；摘要 `list_tag_summaries`；报告 `read_report`（kind=tag）。

**数据扩展工具：** 写作 `data_ext_ops`（resource=table|data_source|data_contract，action=create|write|validate|register|ensure；ensure 仅 table，register 仅 data_source/data_contract；table 的表种类仍用 kind=data|map|…）。只读仍 `list_data_tables` / `describe_data_table` / `list_data_sources` / `list_data_contract_keys` / `describe_data_contract`。

**序列关系工具：** 写作 `series_ops`（action=create|write|validate|run）。只读仍 `list_series_relations` / `describe_series_relation`。

**后处理工具：** 写作 `post_process_ops`（resource=adapter|processor|control。adapter：create|write|validate；processor：create|write|validate|enable；control：set_run|get_run|run）。只读仍 `list_post_process_adapters` / `describe_post_process_adapter` / `list_post_process_processors` / `describe_post_process_processor`。

**开发者 chain trace（debug）：** 每步用稳定 **Step.id**；一轮对话在内存组 `TraceLog`（`input` + `chains[]`：id / kind / status / **visit_key·fp·visit_n·repeat_max** / catfood / tokens / ms / call|handoff…；整轮附 `visit_counts`）。`run_traced` 按 DEC-15 `check_and_record`；超限帧 `visit_ok=false` 并收束。`NTQ_AGENT_DEBUG=1` 或 `NTQ_AGENT_LAB=1`（或 lab/enabled）→ `lab/chains.jsonl`；schema 供远端复用。实现：`infra/loop/trace.py` · `infra/lab/chain_log.py`。不进用户气泡。

**层与目录：** `core/` 一级为 `infra/` · `policy/` · `nav/` · `tools/` · `intents/` · `brand/` · `templates/`。  
`nav/` 与 `intents/` **同层**——`nav/<intent>.py` 只选 chain；`intents/<intent>/` 放 chains / state / classify / prompts。  
支撑（loop / memory / context / present / provider / lab / userspace）进 `infra/`；硬策略与运行旋钮进 `policy/`（模块根 `conf/` 仍是 yaml 可配默认）。  
**文案：** `intents/<intent>/prompts/`；`load_reply` 优先查此处。全局品牌在 `brand/`。

不要另造 `sub_router`：子层也叫 **nav**，用挂载点区分（如 `nav/root`、`nav/search`）。

### Step ABC（nav 与 chain 的必要共性）

二者在 loop 里同构为「一步」，用抽象基类钉死必要特点（实现：`infra/loop/step.py`，[DEC-13](./DECISIONS.md)）：

| 成员 | 含义 |
|------|------|
| `id` / `kind` | 稳定标识；`nav` 或 `chain` |
| `run(ctx) → StepResult` | 读 ctx → 做事 → `short_patch` → `done\|continue\|suspend\|call\|handoff` |
| `decide_policy()` | `llm` / `rule` / `fixed`（默认 fixed；仅显式才进模型） |
| `tool_policy()` | chain **必声明** all/include/exclude；nav 为 `None` |

- **`NavStep`**：选路，通常 `continue` + `next`  
- **`ChainStep`**：做事，必须覆写 `tool_policy`  

禁止为「稍微不一样」再开第三套基类；新节点先归 nav 或 chain。

### call（借用）vs handoff（走错箱）· [DEC-14](./DECISIONS.md)

| | **call** | **handoff** |
|--|----------|-------------|
| 含义 | borrow 别的 intent 的链路取材料 | 进错箱，转让所有权 |
| 最终回复 | **必须接回** 原 intent（`return_to`） | **由目标 intent 收束**；不自动回原箱 |
| 字段 | `call_intent` + `return_to` | `handoff_intent` |
| 典型 | advice 借用 search 查事实再发邀请 | advice 发现其实是 explain |

二者都**不本身耗猫粮**；贵的是目标链上的决策点/补全。默认优先同链工具或 call；handoff 是纠错安全网，不是主路径。

**防环（同 bubble，loop 硬顶，不靠模型自觉）· [DEC-15](./DECISIONS.md)：**

1. **`visit_counts`（计数 + 指纹，不是一次性集合）**  
   - nav 决策键：`nav:<nav_id>→<next>`  
   - chain 键：`chain:<id>` 或 `chain:<id>#<input_fp>`（换输入 = 新键，可再跑）  
   - 工具键：`tool:<name>#<args_fp>`  
   - 同一键次数 ≥ `repeat_max`（Step 上声明，**默认 1**）→ 拒  
2. **`call_stack` 深度 ≤ `CALL_STACK_MAX`（=1）**：禁止 call 套 call；callee 未接回前不得再 call/handoff  
3. **`handoff_hops` ≤ `HANDOFF_HOPS_MAX`（=1）**：同 bubble 最多转让一次  
4. **`intent_visited`**：禁止 handoff 回到已访问 intent（防 A→B→A）  
5. 违约 → 固定收束 / `give_up`，禁止静默重试另一跳  

只信 short，不信 Global/long「好像试过」。实现：`infra/loop/visits.py` · `guards.py` · `types.py`。

---

## 主链（每次请求）

```text
nav → intent → execution chain → output
                         ↘（未完成 / 要换路）→ nav → …
```

一直到有对用户可交的 **output** 才停。

```mermaid
flowchart LR
  N[nav] --> I[intent]
  I --> C[execution chain]
  C -->|output| O[output]
  C -->|未完成或换路| N
```

同构规则：**顶层 Nav 与 intent 内子 nav 是同一循环**；差别只在「候选 intent / chain 集合」和「执行体」。

---

## 四大块

| 组件 | 职责 | 边界 |
|------|------|------|
| **记忆（Memory）** | SSOT：short / long / Global（见下节） | 写少；进模型前投影 |
| **上下文（Context）** | 按决策点组装的投影（见下节）；**不是**存储 | 用完即弃；无封存生命周期 |
| **nav ↔ intent loop** | 选题 → 跑 chain → 记状态 → 续或终 | 各 level 的 nav 共用这套 |
| **intent 私有** | 分支图 + chain 执行体；状态落在 **short memory** | 上层只认进 / 出 / 挂起 |
| **Tool** | 本机可调用能力；**每条 chain 必须声明可用集合** | 闸在执行前；模型提示不能越权 |

记忆与上下文：**两个概念。** Memory 是唯一存储真源；Context 是投影配方（门卫裁剪）。见 [DEC-05](./DECISIONS.md)、[DEC-08](./DECISIONS.md)、[DEC-09](./DECISIONS.md)。Tool 边界见下节与 [DEC-10](./DECISIONS.md)。

---

## Memory：short / long / Global

Memory **不是** Context。进模型的永远是投影；死循环闸与断点续跑靠 Memory 里的硬字段。

| 层 | 是什么 | 生命周期 | 职责 |
|----|--------|----------|------|
| **short memory** | 本 chat bubble 局部执行态：当前 intent、chain 进度、visited、断点 `next`、本轮工具结果指针 | 一个 bubble 内；**未完成 → 封存**（下一 bubble 可读来续）；**完成 → 可清** | 续跑；**防死循环**（硬 visited，不靠 long 摘要「好像试过」） |
| **long memory** | 跨 bubble：任务目标、最近若干任务卡、交付摘要 | 跨 bubble；**要总结、控体积** | 目标不丢；近任务可对比 |
| **Global** | 用户前提 / preferences 等超长前提 | 清会话默认可留 | 不进 short；也不塞进「最近任务」里滚摘要 |

```mermaid
flowchart TB
  subgraph mem [Memory SSOT]
    G[Global]
    L[long memory]
    S[short memory]
  end
  S -->|完成: 目标级结果抽入后清理| L
  S -->|未完成: 封存| S
  mem -->|投影| Ctx[Context]
  Ctx --> Model[决策点 / 合成]
```

**封存 ≠ 写入 long。** 未完成 short 序列化留在会话，等续跑或放弃；完成后再把**目标级结果**抽进 long，然后清 short。

与现状对齐：short ≈ 今日散落在 Task 工作区 / pending / 消息堆里的执行态（应升格为显式 short）；long ≈ Recent 任务卡 + 跨 bubble 目标；Global ≈ `preferences` 等。字段 schema 随实现落地，名词以本节为准。

---

## Context：按决策点组装的投影（不是存储）

Context **不做第三套真源**。它只回答：这一次进模型，从 Memory + 本 hop 材料里裁出哪几块、各多大。

| 槽 | 从哪来 | 规则 |
|----|--------|------|
| **role** | 固定 system / intent 包 / 决策点说明 | 几乎总带；按 intent 换皮，不堆历史 |
| **global_slice** | Global | 硬顶很小；超了只留命中条 |
| **long_slice** | long memory | 近 N 张任务卡 + 当前目标摘要；已有 digest 不堆更早原文 |
| **short_slice** | short memory | **结构化字段优先**（intent、visited、`next`、status）；禁止把整段工具 JSON 再当「记忆」投一遍 |
| **working** | 本 hop：用户句 + 最近 K 对工具 | 大结果截断；旧对清扫；chain 结束可丢 |
| **knowledge_on_demand** | wiki / allowlist 切片 | 仅 chain 声明需要时注入，默认不塞 |

```mermaid
flowchart LR
  G[Global] --> Pack[Context pack]
  L[long] --> Pack
  S[short] --> Pack
  W[本 hop working] --> Pack
  K[按需知识] --> Pack
  Pack --> Gate{门卫够用?}
  Gate -->|是| Model[决策点 LLM]
  Gate -->|否| Trim[压 long / working] --> Pack
```

**门卫：** 够用 → 直接组装；不够 → 先压 long/working（摘要或砍），再业务。预算 = 模型窗 × fraction（不每轮探测 API），再按 **决策点类型** 分配份额（例：`nav/root` 偏 long + 瘦 short；`nav/search` 换路时 short.visited 必带；`chain/synthesize` 偏 short + working）。

**三条硬纪律：**

1. Context **无封存生命周期**——封存是 short 的事；Context 用完即弃。  
2. **防环不靠 Context**——visited 在 short；投影里最多一行「已试路径」。  
3. **每个显式决策点可有不同 pack 配方**（声明在 intent / chain 旁）；禁止一个万能 messages 堆伺候所有 hop。

与现状：现有 A/B/C/D + `memory_gate` / `projection_pack` / `context_pack` 方向对；把 A 的 Task/对话态改挂 **short_slice / long_slice**，D 明确只服务 **当前 chain hop**。不必重做门卫，对齐名词与按决策点分包即可。

---

## 意图判定：逻辑 + 大模型；正则仅不得已

选 **intent** / 子 nav 换路时：

| 手段 | 何时用 |
|------|--------|
| **程序逻辑** | short 状态、visited、固定边、缺口表、pending 默认确认等——确定性、可单测 |
| **大模型** | 显式 **决策点**（语义分流、说不清的换路） |
| **正则** | **仅必不得已**（如极端兜底、品牌泄漏硬拒等非「理解用户话」场景）；**禁止**用口语句式正则当主分流 |

**禁止：** 靠 `FORCE_WORK` / 「执行|重跑|…」一类嘴替短语正则代替 intent 判断。续跑、确认优先读 **short / Task pending**，再决策点，不先扫正则。

**pending 子分流规则先行：** pending 已知时，显式短确认（白名单 fullmatch）与硬叫停（取消/先别跑等，且无改准则意图、无疑问）走**确定性白名单不进模型**；歧义句才进 LLM 决策点；LLM 失败的兜底是 **clarify（追问）**，禁止把无关新请求默认当 confirm 开闸写盘。

**挂起栈（DEC-16）：** 活的 pending 最多 3 件。有栈顶时，决策点先只回答继续还是跳出，输入里只有栈顶。继续才落到确认 / 追问 / 修改 / 叫停。跳出把这件搁到架子上，不丢草稿，同一句话再走根分类。正则仍不负责这句语义。

与 [大模型何时介入](#大模型何时介入) 合读：不是「永远 LLM」，而是 **语义靠 LLM 或状态逻辑；正则不是语义引擎**。

现状：`nav/patterns.py` 弱兜底与口令正则视为 **债**，新路径不得加厚；金标与 probe 以 classifier / 状态为准。

---

## 大模型何时介入

**默认不进模型。** 只有显式声明的 **决策点** 才调用大模型。

| 规则 | 说明 |
|------|------|
| 声明才进 | 节点 / 边标 `decide`（或 `policy: llm`）；未标 = 程序逻辑 / 固定边（**不是**正则口令） |
| 可安插任意步 | 决策点可在 nav 分支，也可在 chain 中段或末尾合成 |
| nav 不自动 LLM | 「凡是 nav 就进模型」禁止；需要语义判断时把该边标成决策点 |
| 典型默认 | `nav/root` 选 intent ≈ 常标 llm；`本地已 miss → 只剩 web` 可为 fixed（零调用） |

一次决策点：模型只推进到**下一条可执行 chain（或无分支短链）** → 执行工具 → 写状态 → 停。下一轮再按需进模型。

---

## Intent 私有状态（可续）→ short memory

未完成的 intent 把链路状态写入 **short memory**，例如：

```text
search: { goal, path: [local_db: miss], next: web_search, status: suspended }
```

下次进入同一 intent：读 short → 跳过已 **visited** → 从 `next` 续，不必从 `nav/root` 重猜。

**策略 run 管线的跨 bubble 进度记 `task.stage`**（`planned → created → written → validated → running → reported`），由 `update_state_from_tool` 按工具结果**唯一推进**（write/patch 例外：旧 validate/结果作废，允许倒退回 `written`）。worker 入口把 stage 折进 presence nudge 指路；空转停住（stall）时把 `stall：stage=…；last_tool=…` 写进 Task milestones——下一句「执行」从断点续，不靠重探磁盘还原现场。

**连击闸按「工具:维度」拆键，轮询不算违约：** 多 action 门面按 action 拆（`strategy_ops:write`），`read_report` 按 `kind+layers+version_id` 拆——连续读多层报告（enum→price→portfolio→rolling）是合法流水线，不得当游走误杀。`read_report` 返回 `running/pending/queued` 时重打是**合法轮询**：不计指纹/连击违约，但同一 bubble 轮询超 `WORKER_RUNNING_POLL_LIMIT` → **优雅收束交还话筒**（话术「作业还在跑，完成后回复「执行」」，挂 pending、milestone 记 `job_polling` 断点），禁止紧循环烧猫粮直到撞闸误报「空转」。

**Guided 自动步（P2-lite）：** 策略执行管（`run.*` / `investigate` / `ops.scan`）里**幂等/无歧义的管线步骤由 harness 直接执行，不问 LLM**：① 读报告（本轮作业刚启动，或 stage 尚不是 written/validated/reported）→ 直接 `read_report`；② 进 bubble 时 `stage=validated`（上轮 validate 过没开跑）→ 直接 `start_strategy_job(ignore_cache)`；③ 开跑前缺目录 → 直接 `create`。**`stage=reported` 表示报告已交付**。已执行策略上的改条件不进开放 worker：程序先加载 `strategy.py` 与 `settings.py`，一次决策只返回 settings `patch`（阈值写死在钩子里时可附完整 `strategy_py`，走现有 write）或一句追问；程序接着 `validate` → `start_strategy_job(ignore_cache)`。validate 或 start 失败只再决策一次，并带上错误和已加载的 how-to，仍然不开放探路。新报告只在这轮作业跑完后呈现。开放 worker 留给第一次写策略，以及尚未执行完的归因/滚动。

**Worker 结构化协议（P1）：** worker 输出除 `{"tool":…}` / `{"reply":…}` 外，可显式声明 `action`（`propose_plan` / `ask` / `deliver`）并携带 `plan` 对象（`kind / one_liner / pool / entry / exits / key / defaults`）。harness 对 plan 做 schema 校验后落 **`task.plan`**（revise 按对象整替，不再整卡重生成；「一句话」结构闸唯一实现在 `plan_object.criterion_line_ok`）。确认卡正则（`reply_detect`）降级为「模型未给 plan 时的过渡兜底」；新路径一律走 plan 对象。

终态显式：`output` / `give_up` / `call(…, return_to=…)` / `handoff(<other intent>)`。步数用尽不是再 nudge 同一类 chain。防环只信 short 的 visited / call_stack / handoff_hops，不信 long 摘要。

---

## 示例：search（找答案）

用户：「xxx 股票上个月财报」

1. `nav/root`（决策点）→ intent = `search`
2. `nav/search` → chain = `local_db_lookup`（可与选路一次给出）
3. 本地无结果 → 写 `path: local_db=miss` → 回 `nav/search`
4. 决策点（或 fixed）→ chain = `web_search` → 工具结果
5. chain / 决策点 → 合成 **output**

三条可计费链路、有 visited、不回头死循环。对比：开放 tool 环 + soft nudge 没有硬 visited，容易空转。例：`local_db_lookup` 的 tools 声明宜 `include: […]`；`web_search` chain 另声明，避免本地探查链误调外网写工具。

---

## Tool：catalog 有，chain 必须声明闸

Tool 本身简单：登记在 catalog，经 `use_tool` 执行。边界不靠提示词自觉，而靠 **execution chain 上的强制声明**。

每条 chain **必须**带 tools 策略（三选一或组合，见解析序）：

| 声明 | 含义 |
|------|------|
| **all** | 本轮 Provider/策略允许的 catalog 全集（仍受写盘 policy 等全局硬闸） |
| **include** | 仅列出的工具名可调 |
| **exclude** | 从基准集合去掉列出的工具 |

**解析序（建议硬约定）：**

1. 若写了 **include** → 可用集 = include（与 all 互斥；写了 include 则忽略 all）  
2. 否则若 **all** → 可用集 = catalog（再扣全局硬禁）  
3. 默认（未声明）→ **拒绝开跑**（或等价于空集）；禁止「忘了写就全开」  
4. 再应用 **exclude**（从上述结果剔除）  
5. 全局硬闸（写路径、redline 等）最后仍可否决单次调用

模型侧只看到闸后的工具说明；执行前再校验一次，越界直接拒、写入 short.visited（记 `tool_denied`），不当成功路径。

与现状：work lane `resolve_allowlist`、explain `WIKI_READ_TOOLS` 已是 **include** 形态；目标是升到 **chain 级显式声明**（all / include / exclude），intent 级可给默认，chain 覆盖。

---

## 落地工作面（相对现状）

顶层 `nav/root` 已有。主要工作是：

1. 固定 loop 契约（进参、出参、`done | suspend | handoff`）
2. 按 intent 定义：子 nav 候选 + 每条 execution chain（**含 tools 声明**）+ 状态字段 + 哪些边 / 节点是决策点（意图判定遵守 [DEC-11](./DECISIONS.md)，不加厚正则）
3. 优先试点 `search`（从现 explain「找答案」拆出），再收紧 `explain`（理解解释）与 `work`

扩展：新 intent → 新执行器 + 其 nav/chain 图；改粗分流 → 只改 `nav/root`；新共用能力 → service；新工具 → catalog + 各 chain 声明是否纳入。与 [DEC-06](./DECISIONS.md) 能力分层一致，名词以本文为准。

---

## 相关文档

- [README](../README.md)
- [架构](./ARCHITECTURE.md)
- [Provider 与 Navigator](./PROVIDER_AND_NAVIGATOR.md)
- [设计与决策](./DECISIONS.md)
- [术语表](../glossary.yaml)
- [用户指南](./USER_GUIDE.md)
