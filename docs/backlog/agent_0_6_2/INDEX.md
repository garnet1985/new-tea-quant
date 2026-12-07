# Agent 0.6.2 方向总表与施工优先级

**总原则：** 准确性 / 不断档第一；猫粮压控后置；语气/语言靠后；模块驾驭需逐模块测 → **先跳过**。

**能力上台阶三柱：** [`AGENT_THREE_PILLARS.md`](./AGENT_THREE_PILLARS.md)  
① 动机（模型×记忆）　② 行为 pattern　③ 记忆/上下文投影

---

## 施工优先级（按序解决问题）

| 序 | 话题 | 文档 | 方向状态 | 实现状态 | 下一动作 |
|----|------|------|----------|----------|----------|
| **P0** | **记忆 M0（薄切片）** | [`MEMORY_TODO.md`](./MEMORY_TODO.md)、[`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) | 已定；准度优先 | 待开工 | **当前第一刀**：schema + API + 投影给 Navigator |
| **P1** | **行为 pattern + 动机** | [`ADVICE_GUIDE_CHAIN.md`](./ADVICE_GUIDE_CHAIN.md)、[`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md) §7 | 链条/桶已定；pattern 需短 plan 后做 | 软硬拒已有；分槽/motive 未做 | M0 后或并行：`refuse_guide` 三槽 + motive |
| **P2** | **实时数据** | [`REALTIME_DATA.md`](./REALTIME_DATA.md) | 分流+工具优先级**已锁定** | 待开工（现仍 oos） | 报价工具 + 降级链 + oos→可执行 |
| **P3** | **记忆 M1（Task/Global/Recent）** | [`MEMORY_TODO.md`](./MEMORY_TODO.md)、STATE | 契约已定 | 待 M0 后 | 结构进主路径（可先胖） |
| **P4** | **Navigator 意图拆细** | [`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md) | 方向确认；E1–E8 未拍 | 未做 | guide 过载先拆一版 |
| **P5** | **报告解读打磨** | [`REPORT_DEPTH.md`](./REPORT_DEPTH.md) | 已确认 | 模板+用途色已落地 | 明细工具/金标可继续 |
| **P6** | **边界/policy 站点同步** | [`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md) | 已确认 | 本地+install 已改 | Drupal 现网配置需手工同步 |
| **P7** | **语言 locale** | [`LOCALE_LANGUAGE.md`](./LOCALE_LANGUAGE.md) | 已确认 | 未做 | **靠后** |
| **P8** | **语气/口吻** | （横切 Global.style / pattern 槽） | 定为涂层非第四柱 | 未单独立项 | **靠后** |
| **P9** | **猫粮 M-cost** | MEMORY M-cost、STATE §4–6 | 后置专项 | 未做 | compact/forget/预算 — **靠后** |
| **P10** | **模块驾驭** | [`MODULE_MASTERY.md`](./MODULE_MASTERY.md) | 方向有 | 未做 | **先跳过**（要逐模块测） |
| **P11** | **识图** | [`VISION_IMAGES.md`](./VISION_IMAGES.md) | 可顺延 | 不做 | 有余力 |
| — | 重型调查链 | [`INVESTIGATE_CHAIN.md`](./INVESTIGATE_CHAIN.md) | **本版不做** | — | 初衷并模块驾驭 |
| — | 长任务横切 | [`LONG_TASK_CROSSCUT.md`](./LONG_TASK_CROSSCUT.md) | 分散带走 | — | 做 worker/记忆时顺手 |

### 已完成（地基）

| 话题 | 文档 | 备注 |
|------|------|------|
| Dock 拖放缩放 + 复位 | [`UX_ASSISTANT.md`](./UX_ASSISTANT.md) | FAB 仍固定右上 |
| 边界 L2 收紧解释权 + 语意门禁 | BOUNDARY、redlines、classifier | 远端 install 需站点同步 |
| 拒→引→硬拒初版 | ADVICE_GUIDE_CHAIN、advice_reply | 整段 soft；未分槽 |
| 报告结果+推论模板 + 用途色 | REPORT_DEPTH、UX | — |
| 荐股语意/链条金标 | `advice_semantic_set`、`advice_chain_check` | — |

---

## 推荐开干顺序（一个一个来）

```text
1. P0  记忆 M0          ← 下一个动手
2. P1  pattern + motive （可短 plan 后做）
3. P2  实时数据
4. P3  记忆 M1
5. P4  Navigator 拆细
6. 其余按表靠后 / 跳过
```

DEC：[`DEC-05`](../../../core/modules/agent/docs/DECISIONS.md)。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 性价比范围；三柱；边界/UX/报告 |
| 2026-12-07 | 总表重排：准度第一；实时已 lock；模块驾驭跳过；P0=记忆 M0 |
