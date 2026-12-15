# Agent — 设计与决策

**模块：** `modules.agent` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

相关：[CONCEPTS.md](./CONCEPTS.md)、[ARCHITECTURE.md](./ARCHITECTURE.md)、[PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)

---

## DEC-01：Navigator 留在 App

- **采用：** 意图分流（guide / worker / …）在本地完成；Website 只按 `ntq.phase` / `ntq.intent` 选模型与计费。
- **理由：** 官网不应替本机决定「这句该不该走工具」。
- **影响：** Provider=`ntq` 时补全出站仍走 `ntq_external`；分流与工具永不外包。

---

## DEC-02：`module_info` 声明工具触及的业务模块

- **采用：** dependencies 列出 strategy / tag / data_* / series_relation / post_process 等工具实际 Facade。
- **理由：** 工具是薄封装，运行时依赖真实存在；只写 infra + ntq_external 会低估 blast radius。
- **影响：** 安装/依赖图与工具目录对齐；仍禁止深导入各业务 `core.*`。

---

## DEC-03：去掉 0.x 兼容别名

- **采用：** 删除 `prompts_root`、`template_path`、`_PRICE_SUMMARY_RE` 等无调用方垫片；evaluate 改用公开 `route_from_kinds`。
- **理由：** 模块仍为 0.x，禁止兼容层。
- **影响：** 本分支已 bump 至 `0.1.2`，本轮清理不另升号。

---

## DEC-04：`PIPELINE_MAX_STEPS` 是极端兜底，不是小任务预算

- **采用：** Worker 单轮默认硬顶抬到 **64**（原 14）。计数范围仍是一次 `Agent.run` / 一条用户消息，不跨轮累积。
- **理由：** 14 实际卡的是正经多工具任务，不是死循环。`ntq` 有猫粮成本闸；步数上限只防极端失控。真·防环其余项（无进展预算、软停可续、设置可调、step trace）见 [`docs/backlog/agent_worker_limits/TODO.md`](../../../../docs/backlog/agent_worker_limits/TODO.md)。
- **影响：** 满步仍抛 `AgentError("这一轮调用次数已到上限，已停止")`；本分支不升 `module_info` 号。
- **补丁（宽闸 + 严审查）：** 每步注入「本轮已试」板；已试指纹软换路再硬停；无进展预算（`WORKER_NO_PROGRESS_LIMIT`）；`list_dir`/`read_file` 本轮 `already_done`；清扫带 outcome 摘要。步数闸只作极端兜底。

---

## DEC-05：Context 以本地状态投影为准（Global / Task + 压缩遗忘）

- **采用：** 用户上下文分为 **Global**（跨任务前提）与 **Task**（单项任务工作记忆）；任务结束后写入 **Recent 任务卡** 供跨任务对比。每轮模型输入是状态的**最小投影**，不是全文 transcript。配套 **压缩** 与 **选择性遗忘**；文档/wiki **按需切片**注入。实现与投影规则见 [`PROVIDER_AND_NAVIGATOR.md`](./PROVIDER_AND_NAVIGATOR.md)（Context / 门卫节）。
- **理由：** 猫粮随用上升主要来自上下文只增不减；碎片式 preferences/pending/compact 不足以约束体积与跨任务引用。
- **影响：** 已替换 `context_block` / session 记忆主路径（0.x 无兼容垫片）；UI 历史可仍读 transcript。清会话默认保留 Global。**Task 仅多步 work**（计划确认 / 借数据等）；一步问答不建 Task。Q1（NL→Global）已拍板不做静默写入，见 [`docs/backlog/agent_0_6_2/OPEN.md`](../../../../docs/backlog/agent_0_6_2/OPEN.md)。
- **版本：** 0.6.2 落地；本分支是否再升 `module_info` 视其它改动。

---

## DEC-06：Agent 按能力分层（Nav / 共用 / 执行器 / 知识 / 服务）

- **采用：**
  - **Nav** = 串起整轮的主链路：用户 prompt → 有序粗 action 列表；不内嵌各 action 执行模版。
  - **记忆、语气** = 全局共用能力，Nav 与执行器共用；不是 Nav 子模块。
  - **执行器** = Agent component，按 action 执行。
  - **知识库** = 全局一份 + 按 component 一份。
  - **回复拼装 / 模版** = 回复器服务；执行器公用能力（ask、工具等）= service。
  - **上下文门卫** = 小特有功能，默认可独立挂入口。
- **理由：** Agent 变大后若按调用顺序揉进一个 pipeline，文档与心智会对不上；按归属分层后 Nav 边界才稳。
- **扩展规则：** 加一种 action → 只加一个执行器；改执行顺序或入口出口 → 只改 Nav；新的共用能力 → 进 service（回复拼装、ask、工具调用同理）。记忆与语气仍是全局共用，不随某一个执行器长大。
- **影响：** 目标结构写入 [ARCHITECTURE.md](./ARCHITECTURE.md)；现有目录逐步对齐，本分支不借此升 `module_info`。细 Nav 图见 [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)。

---

## DEC-07：可复用主链 nav → intent → execution chain；模型仅显式决策点

- **采用：**
  - **统一命名：** `nav`（= router，仅 level 不同）→ **intent**（大类动机；旧称 action / kind 为过渡同义）→ **execution chain**（工具做事的一段，可 1…N 工具）→ **output**，或未完成 / 换路再进 nav。子层也叫 nav（如 `nav/search`），不另造 `sub_router`。
  - **同构循环：** 顶层 Nav 与 intent 内子 nav 是同一 loop；差别只在候选集合与执行体。
  - **记忆 vs 上下文：** 两概念、一套存储。记忆是 SSOT（含 intent 私有 visited / `next` / suspend）；上下文是投影。
  - **大模型介入：** **默认不进**；仅显式声明的决策点（节点/边 `decide` 或 `policy: llm`）才调用。禁止「凡是 nav 就自动 LLM」。一次决策只推进到下一条可执行 chain，执行并写状态后再进模型。
  - **可续：** intent 未完成状态进记忆；续跑跳过 visited，从 `next` 接上。
- **理由：** 开放 tool 环 + soft nudge 无硬路径状态，易空转、费猫粮；把分流与执行收成可复用契约后，search / explain / work 可共用同一骨架。
- **影响：** 运作 SSOT 见 [CONCEPTS.md](./CONCEPTS.md)；[ARCHITECTURE.md](./ARCHITECTURE.md) / [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md) / [glossary.yaml](../glossary.yaml) 对齐目标名词。实现先试点 search（从 explain 找答案路径拆出）；本分支文档落地，不借此升 `module_info`。

---

## DEC-08：Memory = short / long / Global（≠ Context）

- **采用：**
  - **short memory**：一个 chat bubble 内的局部执行态（intent、chain 进度、visited、断点 `next`、本轮工具指针）。未完成 → **封存**可续；完成 → 可清。**死循环闸与断点续跑只靠 short**（硬 visited），不靠 long 摘要「好像试过」。
  - **long memory**：跨 bubble 的任务目标与最近若干任务卡 / 交付摘要；必须总结并维持体积上限。
  - **Global**：preferences 等超长前提；清会话默认可留。不进 short，也不塞进 long 的「最近任务」滚动摘要里。
  - **封存 ≠ 写入 long**：未完成 short 留在会话等续跑或放弃；完成后才把目标级结果抽进 long，再清 short。
  - Context 仍是投影；与 [DEC-05](./DECISIONS.md) 一致，名词 short/long 收口执行态 vs 近任务。
- **理由：** 链路状态与跨 bubble 目标生命周期不同；混在 Task/消息堆里既难续跑也难控猫粮。
- **影响：** [CONCEPTS.md](./CONCEPTS.md) Memory 节为 SSOT；glossary 增 ShortMemory / LongMemory；实现将升格今日散落执行态，本分支文档落地，不借此升 `module_info`。

---

## DEC-09：Context = 按决策点组装的投影配方（不是存储）

- **采用：**
  - Context **不是**第三套真源；只从 Memory + 本 hop 材料按槽组装：`role` · `global_slice` · `long_slice` · `short_slice` · `working` · `knowledge_on_demand`。
  - **short_slice** 结构化字段优先；**working** 只服务当前 chain hop（K 对工具、大结果截断）。
  - **门卫**保留：够用→组装；不够→先压 long/working 再业务。预算 = 模型窗 × fraction；份额按决策点类型分配。
  - 每个显式决策点可声明不同 pack；禁止万能 messages 堆。Context 无封存；防环只靠 short visited。
- **理由：** Memory 已分 short/long/Global 生命周期；再造「上下文存储」会双写。猫粮与漂移来自无差别的全量堆料，不来自缺一套 Context DB。
- **影响：** [CONCEPTS.md](./CONCEPTS.md) Context 节为 SSOT；对齐现有 `memory_gate` / `projection_pack`（A→short/long slice，D→hop working）。glossary 更新 Context / ContextPack。本分支文档落地，不借此升 `module_info`。

---

## DEC-10：Execution chain 必须声明 tools（all / include / exclude）

- **采用：**
  - 每条 **execution chain** 强制声明可用工具，防越界。形态：`all` | `include` | `exclude`（可组合）。
  - **解析序：** `include` 与 `all` 互斥（有 include 则不用 all）→ 得基准集 → 再扣 `exclude` → 再套全局硬闸（写盘等）。**未声明 ≠ 全开**，未声明则拒跑或空集。
  - 模型只见闸后工具表；执行前二次校验；越界拒调并记入 short（如 `tool_denied`），不计入成功路径。
  - Intent 可给默认声明，**chain 覆盖**。现有 work allowlist / explain 只读工具集视为 include 雏形，目标升到 chain 级显式字段。
- **理由：** catalog 是「能有什么」；chain 声明是「这一步许用什么」。提示词挡不住越界。
- **影响：** [CONCEPTS.md](./CONCEPTS.md) Tool 节为 SSOT；glossary 增 ChainToolPolicy。本分支文档落地，不借此升 `module_info`。

---

## DEC-11：意图判定靠逻辑与大模型；正则仅必不得已

- **采用：**
  - 选 intent / 子 nav 换路：**程序逻辑**（short、visited、固定边、缺口表、pending 默认确认等）+ **显式决策点上的大模型**。
  - **正则不是语义引擎。** 除非必不得已（极端兜底、非理解类硬过滤如品牌泄漏），不得用口语句式正则做主分流或「过滤意图」。
  - 续跑 / 确认优先读 short 与 Task pending，不先扫 `FORCE_*` 嘴替短语。
  - 现有 `nav/patterns.py` 弱兜底与口令正则 = **债**：新路径不得加厚；评测以 classifier / 状态为准。
- **理由：** 正则口令脆、和真实意图错位（空转、误箱）；状态机 + 决策点可测、可续。
- **影响：** [CONCEPTS.md](./CONCEPTS.md)「意图判定」节；与 DEC-07（决策点才进模型）合读——语义靠 LLM/逻辑，不是「凡事正则或凡事 LLM」。本分支文档落地，不借此升 `module_info`。

---

## DEC-12：归档为 agent_legacy；同版本 0.6.2 按 intent 成包重建

- **采用：**
  - 原实现曾暂存为 `modules.agent_legacy`，便于对照。CLI 与 BFF 已切到本模块后，归档包删除。
  - 新 `modules.agent` **版本跟 core = 0.6.2**：按 CONCEPTS 重建。**nav（root）与 tools 已从 legacy 迁入**（tools 暂不整改冗余）；其余 intent / loop 按流程图逐个迁。
  - 目录：**intent 成包**（`intents/<name>/{chains,state}`；子 nav 在 `nav/<name>.py`）+ `infra/`（loop/memory/context/present/…）+ `policy/` + `tools`。
- **理由：** 旧 executor/ 扁平结构无法表达同构 nav 与 short 状态；原地改易混债。版本不另开 0.7，与发行 core 对齐。
- **影响：** 产品只保留 `modules.agent`。目录 SSOT 见 [ARCHITECTURE.md](./ARCHITECTURE.md)。

---

## DEC-13：nav 与 execution chain 共用 Step ABC

- **采用：**
  - 抽象基类 **`Step`**：`id` · `kind` · `run(ctx)→StepResult` · `decide_policy()` · `tool_policy()`。
  - 特化：**`NavStep`**（选路、无工具闸）、**`ChainStep`**（必声明 tools）。
  - 统一结果 **`StepResult`**（`done|continue|suspend|call|handoff` + `next` + `short_patch`）。
  - 不靠深继承树堆钩子；第三种节点先归入 nav/chain，重复逻辑 ≥2 再抽 mixin。
- **理由：** 二者本质是 loop 上同构的一步，必要特点必须显式，不能只靠约定或 Protocol 散落。
- **影响：** `core/infra/loop/step.py`；`nav/root_step.py`、`intents/search/chains/*` 作样例。见 [CONCEPTS](./CONCEPTS.md) Step ABC 节。

---

## DEC-14a：confirm 非 root intent；私有子 nav 结果

- **采用：** root 白名单不含 `confirm`。澄清缺槽 / 认计划 = 各 intent **子 nav 私有结果**（如 resume `ask_clarify`、work `blocked_confirm`）。classifier **禁止**输出 confirm；若模型误标，程序改写到 work/search/explain/…。
- **理由：** 「今天股市涨了吗」类问句是 search/explain，不是总门 confirm；真·确认是执行中途态，挂在当前 intent 即可。
- **影响：** [CONCEPTS](./CONCEPTS.md) 白名单；`classifier.md`；`router._remap_confirm_action` 仅作误标兜底。

---

## DEC-14：call（借用）与 handoff（走错箱）分立；硬顶防环

- **采用：**
  - **`call`**：borrow 他 intent 链路；必填 `call_intent` + `return_to`； callee 结束后接回原 intent 出回复。
  - **`handoff`**：误路由转让；必填 `handoff_intent`；由目标收束，不自动回原箱。
  - 同 bubble 硬顶：`CALL_STACK_MAX=1`、`HANDOFF_HOPS_MAX=1`、`intent_visited` 禁回流；违约固定收束。
- **理由：** 一种 goto 无法同时满足「体验上仍是原动机」与「总门判错可纠」；混用必答非所问或死跳。防环不能靠模型自觉。
- **影响：** [CONCEPTS](./CONCEPTS.md) call/handoff 节；`infra/loop/types.py`、`guards.py`。runner 接线时强制 `validate_transition`。

---

## DEC-16：挂起栈最多 3 件；有栈顶时只问继续还是跳出

- **采用：** 一个会话活的 pending 最多 3 件（栈顶 1 件 + 架子最多 2 件），每件保留完整状态。模型每轮只看见栈顶。第 4 件进来时，把最久没回到的那件收成一行（目标、做到哪、策略 key），写入最近任务。最近任务上限仍是 5。活的 3 件加最近 5 行，落盘最多 8 条。有栈顶时，下一句只判断继续还是跳出：继续留在栈顶，沿用确认 / 追问 / 修改 / 叫停；跳出把栈顶挪到架子上，同一句话再做根分类。栈空时说「继续」把架子上最近一件放回栈顶。回去不靠模型在多件里猜。根分类仍是现在的十类，只在栈空或刚跳出之后才走。
- **理由：** 岔开如果丢掉草稿，模型会把新句子吸进当前任务，人跳不出去。多件 pending 若让模型挑选「属于哪一件」，导航会更容易吸错。
- **影响：** `task_memory` 的 `shelf`；`release_pending_plan` 改为搁下而不是丢草稿。界面点选与带帧回放探针见 [`docs/backlog/agent_pending_stack/TODO.md`](../../../../docs/backlog/agent_pending_stack/TODO.md)。本分支不另升 `module_info`。

---

## DEC-15：visit = 计数 + 指纹；nav 决策与 chain 都记；`repeat_max` 默认可调

- **采用：**
  - short.`visit_counts`：键 → 次数。键含 **nav 决策**（`nav:id→next`）、**chain**（可带 input 指纹）、**tool**（args 指纹）。
  - `Step.repeat_max`（默认 `DEFAULT_REPEAT_MAX=1`）；要合法重复的链显式抬高。
  - 换输入 → 新指纹 → 新键，允许再跑；同键超上限 → 拒并收束。
- **理由：** 「进过一次永禁」杀伤合法重试；只记 chain 不记 nav 挡不住选路死循环。
- **影响：** [CONCEPTS](./CONCEPTS.md) 防环节；`infra/loop/visits.py`、`Step.repeat_max`。runner 每步 `can_visit` / `record_visit`。
