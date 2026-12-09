# Agent 0.6.2 backlog

**原则：** 准度 / 不断档第一；locale / 语气靠后；模块驾驭先跳过。  
**模块 SSOT：** [`PROVIDER_AND_NAVIGATOR.md`](../../../core/modules/agent_legacy/docs/PROVIDER_AND_NAVIGATOR.md) · [`ARCHITECTURE.md`](../../../core/modules/agent_legacy/docs/ARCHITECTURE.md) · [`DECISIONS.md`](../../../core/modules/agent_legacy/docs/DECISIONS.md)

本目录只留总表 + 未竟清单。已收口施工稿（记忆、lanes、Nav、猫粮 C0–C5、present D1–D4、报价 RT.1–4、固定 action、拒引链、UX dock 等）**已删**；实现以代码与模块文档为准。

---

## 已收口（一句话）

| 块 | 要点 |
|----|------|
| 记忆 | Global / Task / Recent；门卫压缩；`clear_task`；投影预算 |
| Nav / Action | 粗 action 队列；`run_queue`；E7 用户序；`work` 不在 Nav 再拆 |
| work lanes | strategy / tag / data_* / config；ideate→plan_confirm；五场景；handoff |
| present | D1–D4 命中 / 模版 / `PRESENT_METRICS` / 金标静态闸 |
| 猫粮 | C0–C5：`llm_trace`、packs、裁剪、present 跳过、报告 `layers`、route 可观测 |
| 报价 | `get_spot_quote`；报价走 explain；新闻仍 web/brief |
| 边界 L2 | 本地 content + 远端 `agent_policy` install 口径对齐 |
| 刻意不做 | decision 进 agent；CSV 一键灌库；重型调查链；本版识图 |

---

## 未竟 / 靠后

见 [`OPEN.md`](./OPEN.md)。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-09 | 目录大扫：删已收口专题；剩余并入 `OPEN.md` |
