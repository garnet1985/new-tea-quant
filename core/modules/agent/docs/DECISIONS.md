# Agent — 设计与决策

**模块：** `modules.agent` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

相关：[ARCHITECTURE.md](./ARCHITECTURE.md)、[PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)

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

- **采用：** 用户上下文分为 **Global**（跨任务前提）与 **Task**（单项任务工作记忆）；任务结束后写入 **Recent 任务卡** 供跨任务对比。每轮模型输入是状态的**最小投影**，不是全文 transcript。配套 **压缩** 与 **选择性遗忘**；文档/wiki **按需切片**注入。详细契约见 [`docs/backlog/agent_0_6_2/STATE_AND_CONTEXT.md`](../../../../docs/backlog/agent_0_6_2/STATE_AND_CONTEXT.md)。
- **理由：** 猫粮随用上升主要来自上下文只增不减；碎片式 preferences/pending/compact 不足以约束体积与跨任务引用。
- **影响：** 实现时替换 `context_block` / `build_session_memory` 主路径（0.x 无兼容垫片）；UI 历史可仍读 transcript。清会话默认保留 Global。Q1（自然语言→prefs 提示 vs 静默）待探索；Q2（非 worker 话轮是否开 Task）并 Navigator 意图细化后再定。多 session 非 Phase 1 必做（见该文档 §12.1）。
- **版本：** 方向记录于 0.6.2 规划；落地实现时再视本分支是否已 bump `module_info` 决定是否升号。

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
