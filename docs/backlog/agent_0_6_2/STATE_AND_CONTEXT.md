# Agent 状态与 Context（Global / Task）

**状态：** **记忆轨已收口**（M0/M1/M-cost；`memory_gate` / `projection_pack`；开放问题见 §12）  
**模块：** `modules.agent`  
**相关决策：** [`DEC-05`](../../../core/modules/agent/docs/DECISIONS.md)  
**总计划：** Agent 0.6.2 加强；施工 todo 见 [`MEMORY_TODO.md`](./MEMORY_TODO.md)  

**本阶段优先级：** **准确性 / 不断档第一**；M-cost 管控/总结已首版落地。

**约定：** 做完实现后把结论并入 Agent `ARCHITECTURE` / `PROVIDER_AND_NAVIGATOR` 的 Context 节，并删改本 backlog 或移入 `docs/notes/` 归档。

---

## 1. 问题

- 长会话后猫粮明显上升：transcript、工具结果、重复说明书进入模型上下文后**只增难减**。
- 已有 `preferences` / `pending` / `strategy_key` / LLM compact / 工具工作集清扫，但是**碎片**，没有「全局 vs 任务」契约，也没有系统性的**选择性遗忘**。
- 目标：状态在本地 SSOT；每轮只做**最小投影**；需要的文档**按需检索切片**；压缩与遗忘成对。

## 2. 原则（已锁定）

1. **对话是事件流，不是记忆本体。** UI 可展示完整历史；模型主记忆是状态投影。
2. **双层用户上下文：Global + Task**；另加 **Recent 任务卡** 服务跨任务引用。
3. **压缩 + 选择性遗忘成对：** 该留的变短；不该留的移出模型投影（磁盘可留档）。
4. **按需注入：** 禁止预防性塞全 wiki / 全工具历史。
5. **0.x：直接替换旧拼装逻辑，不做兼容垫片。**
6. **状态在本机；** 不上官网当状态存储；首期不上向量库。

```mermaid
flowchart LR
  subgraph store [本地状态库]
    Global[Global]
    Tasks[Task]
    Recent[RecentTaskCards]
    Docs[DocIndex]
  end
  User[用户话] --> Resolve[解析本轮需要什么]
  Resolve --> Global
  Resolve --> Tasks
  Resolve --> Recent
  Resolve --> Docs
  Global --> Pack[最小Context投影]
  Tasks --> Pack
  Recent --> Pack
  Docs --> Pack
  Pack --> Model[模型补全]
  Model --> Tools[工具]
  Tools --> Tasks
```

## 3. 状态模型

### 3.1 Global（全局）

跨会话、所有任务生效的前提。

| 字段 | 说明 |
|------|------|
| `language` | 回答语言；**显式用户/Global > UI locale > 默认**（细则见 [`LOCALE_LANGUAGE.md`](./LOCALE_LANGUAGE.md)） |
| `style_rules` | 短规则列表（如「回答尽量短」） |
| `default_behavior` | 可选开关（如默认不做资金模拟） |
| `extra_context` | 设置页「补充说明」，硬顶字符 |

- **写入：** 设置页 / CLI `--remember`；自然语言「以后都…」的写入策略见 §12。
- **投影：** 每轮固定小块，有总字符上限。
- **清会话：** 默认**不清** Global（见 §12 若需改）。

### 3.2 Task（当前任务）

单项工作目标的工作记忆。

| 字段 | 说明 |
|------|------|
| `id` | 任务 id |
| `kind` | 如 `strategy_backtest` / `tag_compute` / `explain` / `investigate` |
| `goal` | 一句话目标 |
| `binding` | `strategy_key` / `tag_key` / version 等 |
| `pending` | 待确认门禁（测试计划 / 资金模拟计划 / 标签计划等） |
| `milestones` | 已完成步骤短记 |
| `facts` | 已向用户陈述的关键数字（短） |
| `working_digest` | 任务内压缩摘要 |
| `status` | `active` / `blocked_confirm` / `done` / `cancelled` |

**开闭（已采纳的默认）：**

| 动作 | 规则 |
|------|------|
| **开** | 用户提出明确可执行目标，或 Navigator 进入 worker 做事 |
| **续** | 同一目标下的确认、改参、重跑、排障、读本任务报告 |
| **闭** | 本任务目标已交付最终 reply；或用户明确换题；或取消 |
| **同一任务** | 计划 → 确认 → 执行 → 读报告（同一策略/标签目标） |
| **不宜绑在旧任务上** | 纯知识问（如「夏普怎么算」）→ guide **不开 Task**，或开极轻量 `explain` 且不携带旧工具 JSON |

### 3.3 RecentTaskCard（最近任务卡）

任务进入 `done` 时写入；环长 **N = 5**（实现时可调，见 conf）。

| 字段 | 说明 |
|------|------|
| `task_id` / `kind` / `goal` | 是什么 |
| `binding` | 策略/标签 key、version |
| `metrics` | 可比数字（短） |
| `one_liner` | 一句话结论 |
| `closed_at` | 时间 |

跨任务对比（「比上个更好还是更差」）→ 投影相关 1～2 张卡，必要时再调 `read_*`，**不**回放两段 transcript。

### 3.4 对话态（Dialogue，M0 已落地）

会话内、跨轮可读的**短旗标/草稿**（尚未绑满 Task 时也要不断档）。落盘：`sessions/<id>/state.json` → `dialogue`。

| 字段 | 说明 |
|------|------|
| `advice_guided` | 本会话已做过荐股软拒+引导 |
| `last_motive` | `A`/`B`/`E`/`F`（动机槽；可空） |
| `user_idea_draft` | 用户给出的可验证想法短草稿（硬顶字符） |
| `last_pattern` | 可选：最近命中的 reply pattern 名 |

- **API：** `get_dialogue_memory` / `patch_dialogue_memory` / `dialogue_projection`（`session/dialogue_memory.py`）
- **投影：** Navigator classifier（可选前缀）+ `context_block`
- **清会话：** 清空；**不清** Global（preferences）
- **与 Task：** M1 可将草稿/动机并入 Task；M0 先独立字段，禁止再写回 `facts.advice_guided`

## 4. 每轮 Context 投影（最小组装）

固定顺序；字符预算从后往前砍或按层硬顶（实现定一种，优先保 Global + 本轮用户话）：

1. 产品固定层（identity / redlines——另案继续瘦身）
2. **Global 投影**
3. **对话态投影**（M0；有则注入）
4. **当前 Task 投影**（无则跳过）
5. **相关 Recent 卡**（仅跨任务意图；默认 0～2）
6. **本轮 Doc 切片**（检索命中；单片 + 本轮总计硬顶）
7. **本轮用户话** + **任务内工作集**（最近 **K = 3** 对工具，已 clip）

**不默认进入投影：** 更早任务全文、过期工具 JSON、上一轮已注入的同一 wiki 正文、超 N 的旧卡、完整 transcript（UI 历史除外）。

**Verbatim：** 默认**不**再堆「最近若干轮全文」；至多可选保留**上一轮**用户+助理各一行短摘要（实现时默认关，靠 Task digest）。

## 5. 压缩（Compact）

- **触发：** 任务内工作集超预算；任务关闭前；或轮次/字符墙。
- **动作：** 刷新 `working_digest`；关闭时写 Recent 卡。
- **LLM 摘要：** 只写结构化字段，限制 max_tokens；失败则 extractive。
- **压缩成功后：** 对应原文立即从**投影**移除。磁盘 transcript 可留作 UI/调试，**不是**模型主记忆。

## 6. 选择性遗忘（Forget）

| 触发 | 投影侧遗忘 |
|------|------------|
| 任务关闭 | 该任务逐轮对话与工具原文 |
| 工作集超 K | 更早工具对原文（可留 outcome 一行） |
| Recent 超 N | 最旧卡移出投影（可归档文件） |
| 文档切片已写入 digest 指针 | 下一轮不自动再塞同文 |
| 用户清空任务记忆 | 当前 Task + 可选 Recent |
| 用户清会话 | Task + Recent + transcript；**默认保留 Global** |

## 7. 按需文档

- 索引：`lookup_framework_index` / `search_wiki` / know_how（与「模块驾驭」共用）。
- 每轮按意图检索 → **切片**入座；未命中不注入；禁止预防性全手册。
- 单片与本轮总计硬顶；超限截断并记 trace。

## 8. 与现状映射（替换，非垫片）

| 现有 | 新位置 |
|------|--------|
| `preferences.json` | Global.style_rules / language… |
| 设置「补充说明」 | Global.extra_context |
| `state.pending` / strategy_key / tag_key / facts | Task.* |
| `last_task` | Recent 卡或 Task 快照 |
| `compact_summary.md` | Task.working_digest + 关闭时滚卡 |
| `transcript.jsonl` | UI/审计事件流；默认不进投影 |
| `context_block` / `build_session_memory` | 投影组装器 |

## 9. 可观测与验收

每轮记录：Global / Task / Recent / Doc / 工具各层字符、遗忘丢弃估算、是否 compact。

**验收：** 同一会话连续多个小任务后，单轮输入字符量接近平台，而非随任务数近似线性上升。

另见横切：[`LONG_TASK_CROSSCUT.md`](./LONG_TASK_CROSSCUT.md)（防死循环 / 防一次耗尽猫粮，分散在各主题考虑，不单开大专题）。

## 10. 非目标

- 首期不上向量库。
- 不开放任意 `core/` 源码读入作记忆。
- 不把官网当状态存储。
- 不把 NTQ agent 做成通用 IDE 读仓 agent。

## 11. 实现顺序

1. 本文 + DEC-05（本步）
2. 状态读写 API 与落盘格式
3. 投影组装器替换 `context_block` + `build_session_memory` 主路径
4. 任务开闭 + Recent 卡 + 遗忘触发
5. compact 改挂任务归档
6. 按需文档预算
7. 可观测 + 与旧 packing 基线对比

## 12. 开放问题收口（2026-12-06 讨论）

| # | 结论 | 说明 |
|---|------|------|
| **Q3** | **已锁定** | 任务在**最终面向用户的交付 reply 之后**标 `done`；用户说继续改 → 新开或重新激活 |
| **Q4** | **已锁定** | **清会话不清 Global**；另提供「重置偏好」。产品当前以**单 session** 为主（见 §12.1） |
| **Q1** | **待探索** | 可选：提示「是否写入偏好」**或**静默写入。静默是否够可靠未验证 → Phase 1 实现时做小实验（明确口吻样本集），再定默认；在此之前设置/`--remember` 仍为可靠路径 |
| **Q2** | **方向见 Navigator 文档** | 不能只有 ask vs task。意图族与开 Task 规则见 [`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md)。在细 kind 落地前：**worker 目标开 Task；其余不绑旧工具 JSON** |
### 12.1 单 session vs 多 session

**现状：** API/落盘已有 `session_id` 概念，产品 UI 实质是**单会话**体验。

**单 session + Global/Task/Recent 能覆盖的：**

- 跨任务前提（Global）与单项工作记忆（Task）分离  
- 换题时遗忘旧任务投影，控制猫粮  
- 用 Recent 卡做「和上个策略比」  
- 清会话 / 清任务记忆分层  

**多 session 多出来、单 session 不易等价的：**

- **并行线程：** 两条长讨论同时挂起（例如策略 A 回测对话未完，又开标签专题），单 session 只能串行或靠归档卡，**活泼的双工作区**做不到  
- **心智分区：** 「每个策略一个聊天房间」的文件夹感；单 session 要靠 Task 列表/卡片 UI 补，不是免费得到  
- **分享/导出某一条线** 而不带另一条的噪声  

**结论（Phase 1）：** 猫粮与状态目标**不依赖**多 session；先把单 session 下 Global/Task/Recent 做对。多 session 列为**产品增强候选项**（有并行工作区或强分区需求时再开），不阻塞 Phase 1。

## 13. 修订记录

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 初稿：自 0.6.2 加强计划附录落盘；Phase 1 方向记录 |
| 2026-12-06 | §12 收口：Q3/Q4 锁定；Q1 探索；Q2 并 E；补 §12.1 单/多 session |
