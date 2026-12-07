# 记忆柱（③）讨论纪要 + Todo

**状态：** 待开工（讨论已对齐三柱；细则以 [`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) 为准）  
**归属：** [`AGENT_THREE_PILLARS.md`](./AGENT_THREE_PILLARS.md) 柱③  
**原则重申：** 对话是事件流；**模型主记忆 = 结构化状态投影**；不上向量库；状态在本机。

**本阶段优先级（2026-12-06 锁定）：准确性第一。**  
控制猫粮 / 压缩遗忘 / 投影减肥 = **次要**，归入后续专门优化（见 M-cost），**不挡** M0 与动机/pattern 上台阶。

---

## 1. 讨论结论（本轮）

1. **先做记忆，再做动机与分槽**——动机推断要读「已软拒 / 已给想法 / 当前任务」，没有投影就会每轮失忆。  
2. **记忆首先服务「答对 / 不断档」**，不是首先服务省 token。该留的状态要留全、可读；省猫粮另开专项。  
3. **分两期（准度向）：**  
   - **M0 薄切片（喂动机）：** 对话态旗标 + 投影给 Navigator，接 `refuse_guide` / motive。  
   - **M1 结构（Global/Task/Recent）：** 任务不断档、跨任务可引用；**本期不把「字符平台化」当门禁验收**。  
4. **M-cost（后置）：** compact / forget / 投影预算 / 可观测压测——专门优化任务，见 §2。  
5. **与现有碎片的关系：** `advice_guided`、`pending`、`strategy_key`、`facts`… → 迁入统一记忆；替换而非垫片。  
6. **本期主验收：** 软拒→用户给想法→下一轮仍知道在引导验证；动机/任务绑定不丢。

---

## 2. Todo list

### M0 — 薄记忆（优先，对接三柱 B/C）

| ID | 项 | 说明 | 验收 |
|----|-----|------|------|
| M0.1 | **对话态 schema 定稿** | 在 session state（或 Task.facts）明确字段：`advice_guided`、`last_motive`、`user_idea_draft`（短）、可选 `last_pattern`；字符硬顶 | 文档 + 类型/字典约定进 `session_store` 或新 `memory` 模块 |
| M0.2 | **读写 API** | `get_dialogue_memory` / `patch_dialogue_memory`；清会话时按 Q4 清 Task 态、保留 Global | 单测：写→读→清 |
| M0.3 | **投影一小段给 Navigator** | navigate / advice 组装前注入「对话态」短块（非全文 transcript） | 软拒后下一轮模型或代码能读到 `advice_guided` |
| M0.4 | **写入点挂上** | advice 软拒 → 标 guided；用户给出想法且进 guide/worker → 写 `user_idea_draft`；硬拒不清 guided（或显式策略） | chain 多轮用例：软拒→给想法不断档 |
| M0.5 | **与现有 `advice_guided` 合并** | 去掉重复旗标路径，统一走 M0.1 | 旧调用点改完；测试绿 |

### M1 — Global / Task / Recent（STATE 主体）

| ID | 项 | 说明 | 验收 |
|----|-----|------|------|
| M1.1 | **落盘格式 + API** | Global / Task / Recent 读写；映射 preferences、pending、strategy_key、facts（STATE §3、§8） | 无垫片；旧字段迁完或删除 |
| M1.2 | **任务开闭** | worker 开 Task；交付 reply 后 `done`；换题闭旧开新（Q3）；guide 默认不开 Task（Q2 过渡） | 多任务会话状态机单测 |
| M1.3 | **Recent 卡（准度）** | done 时写卡；跨任务对比能引用 | 「和上个比」有卡可读 |
| M1.4 | **投影组装器（准度向）** | Global/Task/Recent/对话态进主路径；**本期允许偏胖** | 多轮动机/任务不断档；不强制字符下降 |

### M-cost — 猫粮专项（后置，不挡上台阶）

| ID | 项 | 说明 |
|----|-----|------|
| Mc.1 | Compact + 工作集 K | STATE §5 |
| Mc.2 | Forget 触发 | STATE §6 |
| Mc.3 | 投影字符预算与砍层 | STATE §4；「平台化」验收 |
| Mc.4 | 按需文档硬顶 | 禁预防性全手册 |
| Mc.5 | 可观测压测 | 各层字符、遗忘估算 |

### M2 — 增强（不挡 M0/M1）

| ID | 项 | 说明 |
|----|-----|------|
| M2.1 | Q1 偏好静默写入实验 | 「以后都…」是否写入 Global（STATE §12） |
| M2.2 | 多 session UI | 不阻塞 |
| M2.3 | 向量库 | **明确不做**（首期） |

---

## 3. 推荐开工切片（讨论用序）

```text
1. M0.1–M0.2  schema + API          ← 准度
2. M0.3–M0.5  投影进 navigate + 写入 ← 准度
3. —— 穿插 refuse_guide / motive ——
4. M1.1–M1.4  Task/Recent/投影（可先胖）
5. M-cost.*   猫粮专项（以后单独排期）
```

---

## 4. 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 初稿：记忆柱讨论结论 + M0/M1/M2 todo |
| 2026-12-06 | **准确性第一**；猫粮压控拆到 M-cost 后置 |
