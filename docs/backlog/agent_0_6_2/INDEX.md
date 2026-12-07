# Agent 0.6.2 方向总表与施工优先级

**总原则：** 准确性 / 不断档第一；记忆结构落地后做**管控与总结（M-cost）**；语气/语言靠后；模块驾驭 → **先跳过**；意图拆细 **另轨**。

**能力上台阶三柱：** [`AGENT_THREE_PILLARS.md`](./AGENT_THREE_PILLARS.md)  
① 动机（模型×记忆）　② 行为 pattern　③ 记忆/上下文投影

---

## 轨道说明

- **记忆柱** 与 **意图拆细（Intent）分轨**：意图是独立大项目，不接在记忆后面混排。
- **记忆轨已收口。** 结构按能力分层归位（见模块 `ARCHITECTURE`）。六步目录归位已完成（含 `reply/`）。下一刀可接 action 管道打磨或 work 任务分析。

## 施工优先级

| 序 | 话题 | 文档 | 方向状态 | 实现状态 | 下一动作 |
|----|------|------|----------|----------|----------|
| **P0** | **记忆 M0（薄切片）** | [`MEMORY_TODO.md`](./MEMORY_TODO.md)、[`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) | 已定；准度优先 | **已完成** | — |
| **P1** | **行为 pattern + 动机** | [`ADVICE_GUIDE_CHAIN.md`](./ADVICE_GUIDE_CHAIN.md)、[`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md) §7 | 链条/桶已定 | **已完成**（advice `refuse_guide`） | 公共 pattern 引擎以后再抽 |
| **P2** | **实时数据** | [`REALTIME_DATA.md`](./REALTIME_DATA.md) | 分流+工具优先级**已锁定** | **首版完成**（RT.1–4）；跨日双源待做 | 可选续 RT.5–7 |
| **P3** | **记忆 M1（Task/Global/Recent）** | [`MEMORY_TODO.md`](./MEMORY_TODO.md)、STATE | 契约已定 | **首版完成** | — |
| **P9** | **记忆管控 / 总结（M-cost）** | [`MEMORY_TODO.md`](./MEMORY_TODO.md) M-cost、STATE §4–6 | **双分支已锁定** | **已收口**（Mc.1–5 + 窗口 SSOT + clear_task） | 阈值可线上微调 |
| **Intent** | **Navigator（Nav）** | [`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md)、模块 [`PROVIDER_AND_NAVIGATOR.md`](../../../core/modules/agent/docs/PROVIDER_AND_NAVIGATOR.md) | **Nav = 到大类队列就绪**；action 管道不在 Nav | **解析已落地**（模块文档有图）；执行仍单管道只跑队首 | **下一步：** 按 action 接各自管道（Nav 外） |
| **P5** | **报告解读打磨** | [`REPORT_DEPTH.md`](./REPORT_DEPTH.md) | 已确认 | 模板+用途色已落地 | 明细工具/金标可继续 |
| **P6** | **边界/policy 站点同步** | [`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md) | 已确认 | 本地+install 已改 | Drupal 现网配置需手工同步 |
| **P7** | **语言 locale** | [`LOCALE_LANGUAGE.md`](./LOCALE_LANGUAGE.md) | 已确认 | 未做 | **靠后** |
| **P8** | **语气/口吻** | （横切 Global.style / pattern 槽） | 定为涂层非第四柱 | 未单独立项 | **靠后** |
| **P10** | **模块驾驭** | [`MODULE_MASTERY.md`](./MODULE_MASTERY.md) | 方向有 | 未做 | **先跳过**（要逐模块测） |
| **P11** | **识图** | [`VISION_IMAGES.md`](./VISION_IMAGES.md) | 可顺延 | 不做 | 有余力 |
| — | 重型调查链 | [`INVESTIGATE_CHAIN.md`](./INVESTIGATE_CHAIN.md) | **本版不做** | — | 初衷并模块驾驭 |
| — | 长任务横切 | [`LONG_TASK_CROSSCUT.md`](./LONG_TASK_CROSSCUT.md) | 分散带走 | — | 做 worker/记忆时顺手 |

### 已完成（地基）

| 话题 | 文档 | 备注 |
|------|------|------|
| Dock 拖放缩放 + 复位 | [`UX_ASSISTANT.md`](./UX_ASSISTANT.md) | FAB 仍固定右上 |
| 边界 L2 收紧解释权 + 语意门禁 | BOUNDARY、redlines、classifier | 远端 install 需站点同步 |
| 拒→引→硬拒初版 | ADVICE_GUIDE_CHAIN、advice_reply | 已升级 refuse_guide 三槽 |
| 记忆 M0 + refuse_guide | MEMORY_TODO、motives/refuse_guide | 2026-12-07 |
| 报告结果+推论模板 + 用途色 | REPORT_DEPTH、UX | — |
| 荐股语意/链条金标 | `advice_semantic_set`、`advice_chain_check` | — |

---

## 推荐开干顺序

```text
【记忆轨 — 已收】
1. P0  记忆 M0          ✅
2. P1  pattern + motive ✅
3. P3  记忆 M1          ✅
4. P9  M-cost           ✅ 收口

【当前】
· explain **已收口**；identity / feedback **已收口**；confirm **暂缓**（见 [`FIXED_ACTIONS.md`](./FIXED_ACTIONS.md)）
· **下一主项：work**（任务分析 / 计划确认 / 工具环）
· gap 只来自本地缺口表；continues 是续接标记

【可选小补】
· P2 续 / P5 / P6

【靠后 / 跳过】
P7 locale · P8 语气 · P10 模块驾驭 · P11 识图
```

DEC：[`DEC-05`](../../../core/modules/agent/docs/DECISIONS.md)。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 性价比范围；三柱；边界/UX/报告 |
| 2026-12-07 | 总表重排：准度第一；实时已 lock；模块驾驭跳过；P0=记忆 M0 |
| 2026-12-07 | **意图拆细与记忆分轨**；原 P4 改为 Intent 独立专题 |
| 2026-12-07 | 记忆轨下一刀锁定为 **P9 M-cost**（管控/总结/遗忘） |
| 2026-12-07 | **记忆轨收口**；下一话题另选 |
| 2026-12-07 | Navigator **问题解析**落地：粗 action + 用户顺序；分管道未接 |
| 2026-12-07 | explain 收口；identity/feedback 收口；confirm 暂缓；下一刀 work |
