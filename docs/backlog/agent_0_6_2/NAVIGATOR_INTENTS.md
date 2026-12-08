# Navigator 意图方向（加型，非只 ask / task）

**状态：** 方向已确认。**2026-12-07 大类已落地**：`identity` / `redline` / `advice` / `explain` / `work` / `feedback` / `confirm` / `out_of_scope`。`gap` 是本地缺口表，不是模型标签。`continues` 是续接标记。`work` 先不拆（二次分流见 [WORK_LANES.md](./WORK_LANES.md)）。下文 §1–§3 里的 `guide` / `advice=荐股` 是旧名，以模块 `PROVIDER_AND_NAVIGATOR.md` 为准。  
**模块 SSOT：** [`PROVIDER_AND_NAVIGATOR.md`](../../../core/modules/agent/docs/PROVIDER_AND_NAVIGATOR.md)「Navigator（Nav）范围」——**Nav = 进入各 action 执行管道之前**；各 action 自己的执行模版不在 Nav。  
**相关：** [`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) §12 Q2、[`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md)、`classifier.md`、Agent DEC-01、[`WORK_LANES.md`](./WORK_LANES.md)（`data_ext` = custom 模块作用域）  
**产品动机：** 当前 `guide` 过载；状态机要按意图决定「开不开 Task / 带什么投影」；抱怨 ≠ 知识问 ≠ 动手。

**产品确认（2026-12-06）：**  
- **ask / task 两分太粗**，本轮就要拆得更细（按 §3 意图族落地一版，不必一次完美）。  
- **以后再扩展** kind / Task.kind；遵循「有行为差才加 kind」，避免一次性爆炸。  
- **补充（同日）：** Navigator 宜同时想清 **reply pattern**（回复怎么拼），与 kind（交给谁）正交；见 §7。

---

## 1. 现状（事实）

本机有序 kinds（见 `classifier.md` / `router.py`）：

| kind | 大致行为 |
|------|----------|
| `advice` | 荐股红线 → 固定/列表策略摘要，不下手写策略 |
| `out_of_scope` | 实时行情终端类 → 固定文案 |
| `identity` | 品牌短介 → 固定文案 |
| `guide_arch` | 架构原理 → guider 架构轨 |
| `guide` | **大杂烩**：用法、读报告、说明书、排障思路、闲聊、新闻、策略思路… → wiki guider，偶发 handoff worker |
| `worker` | 动手：写改跑校验扫描标签、研究假说验证 |

Pipeline 按 `decision.kind` 分支；清单可排队（先讲后问是否做事）。

**痛点：**

1. `guide` 内行为差很大，但状态层只能当成「非 worker」。  
2. 用户话可能是**抱怨 / 反馈 / 情绪**，不是「问知识」也不是「下任务」。  
3. 与 DEC-05：**哪些意图开 Task、哪些只吃 Global**，不能再用「ask vs task」两分。  
4. 放宽边界后：`advice` / `out_of_scope` / 研究向解释的边界要更细，不能全靠一个 `guide`。

---

## 2. 方向原则（已锁定）

1. **Kind 必须改变系统行为**才值得新增，例如：不同工具集、是否开 Task、不同 present/固定文案、不同远端 `ntq.intent` / 计费档。仅话术语气不同 → **不要**新 kind。  
2. **本地 Navigator 仍出 kinds**（DEC-01）；远端只按 phase/intent 选模计费，不替本机分流。  
3. **与 Task 契约对齐：** 每个 kind（或 kind 族）声明：`opens_task` / `task_kind` / 投影要什么（见 STATE §3）。  
4. **先拆 `guide` 过载，再考虑加全新大门类**；`worker` 可保留为「动手总类」，子类型优先用 Task.kind，避免 Navigator 爆炸。  
5. **金标驱动：** 每加一个对外 kind，先加 evaluate 正反例，再改 classifier / regex。  
6. **多问顺序（2026-12-07 锁定，取代「固定 rank 把红线永远提前」）：**  
   - 一句里多个问/任务 → **一轮回复按用户出现顺序分段答完**（能固定文案的直接答；要工具的按序做或按序写清下一步）。默认不再「只做第一项、其余问要不要」。  
   - **稳定序 = 用户话里的先后。**  
   - **拓扑只加硬依赖边**：同一子句上的闸门先于该子句的执行（荐股句先拒/引导，不把别的问整段提前）；未确认门禁挡住的动手排在确认之后。没有依赖就不要重排。  
7. **语气：** Navigator 可出短 `tone`（如平和 / 不耐烦 / 不满 / 客气）。**不是新 kind**，不改变顺序与红线，只影响措辞。

---

## 3. 建议的意图族（方向级，非最终枚举）

实现时可合并命名；此处按**行为差**分组。

### 3.1 闸门族（安全 / 责任）

| 方向名 | 行为要点 | 开 Task？ |
|--------|----------|-----------|
| `advice` | 真荐股 / 该买哪只 | 否 |
| `out_of_scope` | 明确未提供的能力（如实时未接入时） | 否 |
| （演进）`capability_gap` | 友好「暂未接入」——可与 oos 合并或替换文案策略 | 否 |

与 BOUNDARY：L3 走 `advice`；L2 解释**不要**进 `advice`。

### 3.2 品牌 / 架构族

| 方向名 | 行为要点 | 开 Task？ |
|--------|----------|-----------|
| `identity` | 短品牌 | 否 |
| `guide_arch` | 架构原理 | 否（或极轻 explain，默认否） |

### 3.3 认知 / 对话族（今日塞在 `guide` 里）

| 方向名 | 行为要点 | 开 Task？ |
|--------|----------|-----------|
| `howto` | 怎么配、怎么用、入口在哪 | 否 |
| `explain_result` | 解释报告 / 工具数字 / 研究向点名个股 | **可选**短 Task（绑定当前策略），默认轻量 |
| `knowledge` | 新闻宏观名词（可搜网） | 否 |
| `strategy_ideas` | 策略思路（非荐股、本轮不写码） | 否；同意测试后再 `worker` |
| `chitchat` | 寒暄、谢谢、短续聊 | 否 |
| `feedback` | **抱怨 / 不满 / 产品反馈**（非具体排障） | 否；可引导反馈渠道；**不要**当 howto 长篇教 |

`feedback` vs `investigate`：  
- 「你们这破 AI 什么都拒」→ `feedback`  
- 「validate 报这个错帮我看」→ 进动手/排障（`worker` + Task.kind=investigate）

### 3.4 动手族

| 方向名 | 行为要点 | 开 Task？ |
|--------|----------|-----------|
| `worker` | 写改跑扫标签、确认后执行 | **是**（Task.kind 细分：backtest / tag / …） |
| （Task 内）`investigate` | 排障链条 | **是**；Navigator 可仍出 `worker`，由 Task.kind 或正则升级 |

**方向选择（默认）：** Navigator 对外少加 `investigate` kind，避免与 `worker` 双轨；排障用 **worker + Task.kind=investigate**（接加强计划 K）。若金标证明分流常错，再提升为独立 kind。

---

## 4. 与状态投影的挂钩（方向）

| 意图族 | Global | 当前 Task | Recent |
|--------|--------|-----------|--------|
| 闸门 / 品牌 / chitchat / feedback | 要 | 一般不带旧工具 JSON | 不要 |
| howto / knowledge / strategy_ideas | 要 | 不带 | 不要 |
| explain_result | 要 | 若用户指「这个策略」可绑 binding | 对比类才带卡 |
| worker / investigate | 要 | **开/续 Task** | 跨任务对比时 |

这解决 STATE Q2：不再用「纯问答一律不开 Task」，而用**意图族**决定。

---

## 5. 远端 `ntq.intent`（方向）

- 本地 kind 变细后，映射到现有或少量新增 intent（计费/选模），**禁止**为每个本地细 kind 都强制新远端车道。  
- 原则：计费行为相同则共用 intent（如多个 guide 子类都可 `guide`）；仅质量档必须拆时再加。  
- 细则做到 E 与官网协议时再写对照表。

---

## 6. 明确非目标（本方向）

- 一次把 `guide` 拆成十几个对外 kind 并全部上线。  
- 用远端代替本地 Navigator。  
- 把「语气」当成新 kind（语气只是 `tone` 涂层）。  
- 把每个 pattern 槽都加成新 kind（应用 pattern，不要炸 kinds）。

---

## 7. Reply pattern（与 kind 正交；方向草稿）

**问题：** 现在 Navigator 主要出 `kind`（交给谁），但「回复怎么拼」散落在固定文案 / present / plan 确认里，advice 软拒+引导也像临时特例。

**想法：** Navigator（或紧随其后的编排层）除了 kind，还可带一个 **reply pattern**——有序槽位，描述本轮对外回复的骨架：

| pattern 示意 | 槽位 | 今天已有影子 |
|--------------|------|----------------|
| `refuse_guide` | `[refuse] → [guide] → [disclaimer?]` | advice 软拒+引导 |
| `oos_redirect` | `[out_of_scope] → [further_question]` | oos 固定文案末尾可问别的 |
| `plan_confirm` | `[plan] → [confirm]` | worker 测试计划确认 |
| `work_present` | `[code/work] → [report]` | worker → present 模版 |
| `explain_result` | `[result] → [inference] → [next]` | REPORT_DEPTH |

**原则：**

1. **kind ≠ pattern**：`advice` + `refuse_guide`；`worker` + `plan_confirm` 再 `work_present`。  
2. **有行为差才加 pattern**（不同槽、不同是否固定文案/是否要 confirm）。  
3. **先从 advice 的 A/B/E 动机桶把 `refuse_guide` 做实**，再抽公共编排；不要先上完整 pattern 引擎。  
4. 槽位内容：固定文案 / 短模型填空 / 工具结果，在 pattern 里声明，避免「整段自由发挥」。

与 [`ADVICE_GUIDE_CHAIN.md`](./ADVICE_GUIDE_CHAIN.md) 动机桶：桶只影响 `[guide]` 槽怎么填，不新开 kind。

---

## 8. 延后细谈（做到分类 E 时）

| # | 问题 |
|---|------|
| E1 | 对外 kind 最终名单与命名（`howto` 是否叫 `guide_howto` 等） |
| E2 | `explain_result` 默认是否开短 Task |
| E3 | `feedback` 固定文案 vs 短模型回复；是否打点到官网反馈 |
| E4 | `out_of_scope` 与实时数据接入后的迁移（方向见 [`REALTIME_DATA.md`](./REALTIME_DATA.md)） |
| E5 | classifier.md / regex / gold_set 增量计划与优先级（先拆哪几个 guide 子类） |
| E6 | 本地 kind → `ntq.intent` 对照表 |
| E7 | ~~queue 固定 rank~~ → **已改为：用户顺序 + 硬依赖拓扑**（实现待接 classifier/pipeline） |
| E8 | reply pattern 名单、谁组装（Navigator vs pipeline）、与 present 边界 |

## 9. 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 方向稿：意图族、与 Task/BOUNDARY 挂钩；细节延后 |
| 2026-12-06 | 产品确认：本轮先拆细（相对 ask/task）；后续再扩展 |
| 2026-12-06 | 草稿：kind 与 reply pattern 正交；先 advice `refuse_guide` |
| 2026-12-07 | **锁定：** 多问按用户顺序一轮答完；拓扑仅硬依赖；`tone` 涂层非 kind |
| 2026-12-07 | **问题解析落地**：粗 action（identity / advice / explain / work / feedback / gap / confirm）；未知 action→explain；坏 tone→neutral。不在这一步拆 work |
