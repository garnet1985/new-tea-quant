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
