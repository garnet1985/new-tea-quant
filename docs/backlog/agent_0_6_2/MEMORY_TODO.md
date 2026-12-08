# 记忆柱（③）讨论纪要 + Todo

**状态：** **记忆轨已收口**（M0 / M1 / M-cost Mc.1–5 + 模型窗口 SSOT + `clear_task_memory`）。细则以 [`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) 为准。  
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

### M0 — 薄记忆（优先，对接三柱 B/C）— **已完成**

| ID | 项 | 说明 | 验收 |
|----|-----|------|------|
| M0.1 | **对话态 schema 定稿** | `state.json["dialogue"]`：`advice_guided` / `last_motive` / `user_idea_draft` / `last_pattern`；硬顶见 conf | ✅ `dialogue_memory.py` |
| M0.2 | **读写 API** | `get_dialogue_memory` / `patch_dialogue_memory`；`clear_session` 清对话态，保留 preferences | ✅ 单测 |
| M0.3 | **投影一小段给 Navigator** | `dialogue_projection` → classifier user 块 + `context_block` | ✅ route 传 `session_id` |
| M0.4 | **写入点挂上** | 软拒 → `mark_advice_guided`；guide/worker/arch → `note_user_idea_if_guided` | ✅ pipeline |
| M0.5 | **与现有 `advice_guided` 合并** | 从 facts 迁出；API 仍走 `advice_guided_offered` / `mark_advice_guided` | ✅ 无双写 |

### M1 — Global / Task / Recent（STATE 主体）— **首版完成**

| ID | 项 | 说明 | 验收 |
|----|-----|------|------|
| M1.1 | **落盘格式 + API** | `state.json`=`task`/`recent`/`dialogue`；Global=`preferences`→style_rules | ✅ 旧 flat 加载时迁入 Task |
| M1.2 | **任务开闭** | worker `ensure_worker_task`；交付 `sync_after_worker_reply`；换题闭旧 | ✅ 单测 |
| M1.3 | **Recent 卡（准度）** | done 写卡；环长 conf；投影 0～2 | ✅ |
| M1.4 | **投影组装器（准度向）** | `context_block`：Global→对话态→Task→Recent | ✅ 可先胖 |

### M-cost — 管控 / 总结 / 遗忘 — **已完成（首版）**

**产品一句话：** 本机记忆可近乎无限；**真正硬顶是「每轮塞进模型的 context」**（外加猫粮与延迟）。超投影 threshold → 总结 → 压缩进 Task/会话摘要 → 重要内容本地 archive（有磁盘上限）→ 投影侧遗忘。

**约束分层（2026-12-07 对齐）：**

| 层 | 上限性质 | 说明 |
|----|----------|------|
| 本机状态 / transcript / archive | 软顶（磁盘配额） | 可很大；archive 要有总大小/份数上限，防占盘 |
| **模型 context** | **硬顶** | 官网车道：`deepseek-flash` / `MiniMax-M3.1-Flash` 官方约 **1M**；`guide*` 常用 **glm-4-flash ≈ 128K** → 投影预算按**最窄车道**或分相位预算 |
| 猫粮 / 延迟 | 产品顶 | 即使窗口够大，也不应每轮塞满；质量上亦有「中间丢失」 |

**双分支（已锁定，与主流同构）：**

```text
估投影占用 vs threshold
    ├─ 够用 →【业务轮】拼投影 → 答/干活（可轻裁工具结果；不另开总结）
    └─ 不够用 →【管控轮】compact（模型或抽取）→ 写 digest / 归档
                 → 投影侧遗忘原文 → 再进业务轮（瘦投影）
```

- **多数轮是业务轮**；只有逼近上限才管控。  
- 管控与业务**不要混在同一次「又总结又干活」里**。  
- 窗口够用时：Task 携带投影即可。  
- 不够用时：单独 compact 请求写 digest；重要信息进本地 archive（有磁盘配额）。

**现状：** 门卫 + 窄/宽车道预算（`projection_pack`）+ digest/archive + 回包 `memory` 可观测已接线。阈值可按线上再调。

| ID | 项 | 说明 | 验收 |
|----|-----|------|------|
| Mc.1 | **阈值 SSOT + Compact** | 门卫 `memory_gate`；触达 → LLM/抽取式 → `compact_summary` + `Task.working_digest` | ✅ 首版 |
| Mc.2 | **归档** | compact 快照进 `archive/compact-*.md`；份数/字节配额 | ✅ 轻量首版 |
| Mc.3 | **Forget 触发** | 有 LLM/抽取摘要后投影只带摘要+verbatim（不再堆更早抽取）；工具 K 清扫仍在 | ✅ 投影侧首版；清会话/换题已有 |
| Mc.4 | **投影字符预算** | 窄/宽车道总预算 + 分层硬顶；从后往前砍（`projection_pack`） | ✅ 首版 |
| Mc.5 | **可观测** | `run` 回包 `memory`：branch/compacted/lane/chars/layers_* | ✅ 首版 |

**建议开工序：** Mc.1 → Mc.3 → Mc.2（若已顺带）→ Mc.4 → Mc.5。

### M2 — 增强（**不进本轨收口**）

| ID | 项 | 处置 |
|----|-----|------|
| M2.1 | Q1 偏好静默写入 | **推迟**：设置/`remember` 已够用；静默实验另开 |
| M2.2 | 多 session UI | **推迟**：产品仍单 session（STATE §12.1） |
| M2.3 | 向量库 | **明确不做** |

另已补：`MODEL_CONTEXT_WINDOW_TOKENS` SSOT；`Agent.clear_task_memory`。

---

## 3. 推荐开工切片

```text
1. M0 … ✅
2. M1 … ✅
3. M-cost Mc.1–Mc.5 … ✅
记忆轨收口 → 总表见 [INDEX.md](./INDEX.md)（work / Action 管道已收；换轨 P2/P5/P6 等）
```

---

## 4. 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 初稿：记忆柱讨论结论 + M0/M1/M2 todo |
| 2026-12-06 | **准确性第一**；猫粮压控拆到 M-cost 后置 |
| 2026-12-07 | M0 落地：`dialogue_memory` + Navigator 投影 + facts 迁移 |
| 2026-12-07 | M1 首版：Global/Task/Recent + worker 开闭 + 投影主路径 |
| 2026-12-07 | **M-cost 升为记忆轨下一刀**（threshold→压缩/归档/遗忘） |
| 2026-12-07 | **锁定双分支**：够用→业务轮；不够用→管控轮再业务（主流同构） |
| 2026-12-07 | Mc.1–3 首版：`memory_gate` + digest/archive 配额 |
| 2026-12-07 | Mc.4–5：`projection_pack` 窄/宽车道 + `memory` 回包 |
| 2026-12-07 | **记忆轨收口**：窗口 SSOT + clear_task_memory；M2 推迟/不做 |
