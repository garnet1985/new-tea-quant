# Agent 0.6.2 方向总表

**总原则：** 准确性 / 不断档第一；语气/语言靠后；模块驾驭先跳过。  
**三柱：** [`AGENT_THREE_PILLARS.md`](./AGENT_THREE_PILLARS.md)（动机 · 行为 pattern · 记忆/投影）

---

## 本轨状态（2026-12-08）

**已收口**

| 块 | 要点 | 文档 / 入口 |
|----|------|-------------|
| 记忆轨 | M0 / M1 / M-cost（门卫、投影、compact、clear_task） | [`MEMORY_TODO.md`](./MEMORY_TODO.md)、[`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) |
| 固定 action | `identity` / `feedback`；`explain` | [`FIXED_ACTIONS.md`](./FIXED_ACTIONS.md) |
| work lanes | Nav 只出 `work`；lane+kind 闸；ideate→plan_confirm；五场景；handoff 同轮换闸；非 strategy 补刀；契约冒烟 | [`WORK_LANES.md`](./WORK_LANES.md) |
| Action 管道 | `run_queue` 全队列；E7 正则用户序 + 同跨度闸门 | [`PROVIDER_AND_NAVIGATOR.md`](../../../core/modules/agent/docs/PROVIDER_AND_NAVIGATOR.md)、[`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md) §E7 |
| 刻意不做 | decision 进 agent；CSV 一键灌库；Nav 再拆 work | WORK_LANES |
| cancel_job | pending 真删队；running **不装停**（如实「已开跑无法停下」） | agent `cancel_job` |
| 模块/包/池 | custom 开关；策略 zip 导出导入；股票池干跑 | `list_custom_modules` / package / `preview_stock_filter` |
| 报告/市场/清理 | 实体榜+曲线；settings 补丁；市场只读；版本/扫描清理；后处理试跑 | agent 新工具 |
| present 双轴 D1–D4 | 命中+scan/attr；`PRESENT_METRICS`；金标静态闸 | `present.py` / `present_metrics.py` / `evaluate/present_gold_set.py` |

**暂缓 / 诚实缺口**

| 项 | 说明 |
|----|------|
| Nav `confirm` | 缺槽中间态，方向未拍板（≠ worker `plan_confirm`） |
| `config_ops` 写盘 | 仅引导配置页；不进 handoff |
| 细 Nav kind / 公共 pattern 引擎 | 有行为差再加；以后再抽 |

**约定**

- `gap` = 本地缺口表，不是模型标签；`continues` = 续接标记  
- 记忆柱与 Intent **分轨**（Intent 大类已落地，细拆另案）

---

## 施工表（剩余）

| 序 | 话题 | 文档 | 状态 | 下一动作 |
|----|------|------|------|----------|
| **P2** | 实时数据 | [`REALTIME_DATA.md`](./REALTIME_DATA.md) | RT.1–4 首版 | 可选 RT.5–7 / 跨日双源 |
| **P5** | 报告解读 | [`REPORT_DEPTH.md`](./REPORT_DEPTH.md) | D1–D4 命中/模版/SSOT/金标 | D5 FED 薄对照 / 猫粮换轨 |
| **P6** | 边界/policy 站点 | [`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md) | 本地+install | Drupal 现网手工同步 |
| **P7** | locale | [`LOCALE_LANGUAGE.md`](./LOCALE_LANGUAGE.md) | 未做 | **靠后** |
| **P8** | 语气 | — | 涂层非第四柱 | **靠后** |
| **P10** | 模块驾驭 | [`MODULE_MASTERY.md`](./MODULE_MASTERY.md) | 未做 | **先跳过** |
| **P11** | 识图 | [`VISION_IMAGES.md`](./VISION_IMAGES.md) | — | **不做**（本版） |
| — | 重型调查链 | [`INVESTIGATE_CHAIN.md`](./INVESTIGATE_CHAIN.md) | — | **本版不做** |

已完成地基（记忆 M0–M-cost、P1 refuse_guide、边界 L2、UX Dock、荐股金标等）见各专题文；不再在总表重复施工行。

---

## 换轨建议

本截（记忆 + work lanes + Action 管道）已完。下一刀是**换轨**，不是再磨 lane/闸：

1. 有真库时手工走五场景（手感）  
2. 或 P5 / P2 续 / P6  
3. 或拍板 Nav `confirm`（保留 / 并入 / 删除）

DEC：[`DEC-05`](../../../core/modules/agent/docs/DECISIONS.md)。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06～07 | 三柱；记忆轨；Intent 分轨；Nav 大类；explain/identity/feedback；confirm 暂缓 |
| 2026-12-08 | work lanes + handoff + 五场景冒烟；Action 管道 E7；**本文件收口清理**（去「只跑队首 / 下一主项 work」等过时表述） |
