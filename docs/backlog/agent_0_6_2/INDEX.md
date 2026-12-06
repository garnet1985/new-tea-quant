# Agent 0.6.2 方向索引与施工优先级

**产品确认（2026-12-06）：** 从**性价比**出发；**UX 相关全部做**；本版主范围约等于下方 **P1 + P2**（含完整 UX）。  
重型调查链不做；识图可顺延。

---

## 本版要做（按推荐施工序）

### A. UX 全做（性价比高、用户反馈硬）

| 文档 | 内容 |
|------|------|
| [`UX_ASSISTANT.md`](./UX_ASSISTANT.md) | **拖动优先**、有限缩放、记忆位置尺寸；回复**按用途**用样式（与报告绑着做） |

### B. P1 体验质感（紧跟 UX / 可并行）

| 文档 | 内容 |
|------|------|
| [`REPORT_DEPTH.md`](./REPORT_DEPTH.md) | 结果+推论；解读口吻；低理解成本引导 |
| [`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md) | L2 解释权放宽；本地+远端 policy 对齐（改文案级，性价比高） |
| [`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md) | 相对 ask/task **先拆细一版**（先拆 guide 过载，以后再扩） |
| [`LOCALE_LANGUAGE.md`](./LOCALE_LANGUAGE.md) | 默认跟系统；用户优先；少黑话少混杂；（UI词）索引 |

### C. P2 第二波能力

| 文档 | 内容 |
|------|------|
| [`REALTIME_DATA.md`](./REALTIME_DATA.md) | 当日实时多源；昨日起历史；双源分述 |
| [`MODULE_MASTERY.md`](./MODULE_MASTERY.md) | 会用模块 + custom 找入口；矩阵/index/know_how 分批 |

### D. 底座（建议薄做，服务猫粮，不挡 UX）

| 文档 | 本版态度 |
|------|----------|
| [`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md) | **必要但可分期**：先落地压缩/遗忘/投影减肥（直接省猫粮）；完整 Global/Task/Recent 可与 P1 并行迭代，不必等「完美状态机」才上 UX |
| [`LONG_TASK_CROSSCUT.md`](./LONG_TASK_CROSSCUT.md) | 横切：做状态与 worker 时带走，不单独立项 |

---

## 本版不做 / 顺延

| 文档 | 态度 |
|------|------|
| [`INVESTIGATE_CHAIN.md`](./INVESTIGATE_CHAIN.md) | 重型调查链 **不做**；初衷并 `MODULE_MASTERY` |
| [`VISION_IMAGES.md`](./VISION_IMAGES.md) | 辅助信息；**复杂则顺延**后续版本 |

DEC：[`DEC-05`](../../../core/modules/agent/docs/DECISIONS.md)（状态投影方向）。

---

## 推荐迭代切片（性价比）

```text
1) UX dock 拖动+有限缩放          ← 快、可见 【进行中/本切片】
2) 边界 L2 放宽（本地+远端 policy）← 快、降拒答抱怨
3) 报告解读 + 回复样式按用途      ← 绑在一起
4) Context 减肥：压缩+遗忘+工作集 ← 省猫粮（状态机可随后加厚）
5) Navigator 拆细一版 + 语言规则
6) 实时数据
7) 模块矩阵 / index（分批）
8) 识图（有余力）
```

**进度：** Dock 拖动 + 有限缩放 + localStorage 已实现（`assistantChatDock` / `dockLayout.js`）；FAB 仍固定右上；回复样式按用途尚未做。

若排期只够前 **1–4**，已覆盖：挡住做事、乱拒绝、报告难懂、猫粮上涨——与用户反馈最对齐。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 性价比范围：UX 全做 ≈ P1+P2；状态薄做；调查链/识图收缩 |
