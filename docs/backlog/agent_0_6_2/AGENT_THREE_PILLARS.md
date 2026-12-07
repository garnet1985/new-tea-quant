# Agent 能力上台阶：三大方向

**状态：** 产品方向已提出（2026-12-06）  
**一句话：** 动机推断（模型×记忆）+ 行为 pattern（分类分层）+ 对话记忆（context 投影）——三者齐才能上服务台阶；单点补丁不够。

---

## 1. 三柱关系

```mermaid
flowchart TB
  User[用户话] --> Nav[Navigator 决策]
  Mem[结构化记忆 / Context 投影] --> Nav
  Nav --> KP["kind + pattern + motive"]
  KP --> Assemble[按槽组装回复 / 工具]
  Assemble --> Mem
```

| 柱 | 含义 | 已有落点 | 还缺什么 |
|----|------|----------|----------|
| **① 模型引导 / 动机** | 用模型（偏强 navigate）+ 记忆推测动机，少从出发点错 | classifier、A/B/E/F 桶已定、语意门禁 | motive 输出；与记忆交互；低置信升档 |
| **② 行为 pattern** | 回复/流程按槽拼，分类分层；kind≠pattern | advice 软硬、plan confirm、present 影子 | 显式 `pattern`；`refuse_guide` 真三槽；再抽公共编排 |
| **③ 记忆力** | 对话记忆 = **状态投影**，不是全文塞模型 | `advice_guided`、pending、STATE 方向 | Global/Task/Recent 落地；压缩+遗忘；「已引导/已给想法」可读 |

**依赖：** ③ 支撑 ①；①+② 决定每轮怎么回；② 让 ① 的结论变成可控行为。

---

## 2. 和本版其它文档的映射

| 柱 | 主文档 |
|----|--------|
| ① 动机 | [`ADVICE_GUIDE_CHAIN.md`](./ADVICE_GUIDE_CHAIN.md)、[`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md) |
| ② pattern | [`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md) §7 |
| ③ 记忆 / context | [`STATE_AND_CONTEXT.md`](./STATE_AND_CONTEXT.md)、[`LONG_TASK_CROSSCUT.md`](./LONG_TASK_CROSSCUT.md) |

Navigate 算力：协议已倾向「分流用强分类档」——归 ①，不替代 ②③。

---

## 3. 建议施工序（上台阶用）

```text
A. ③ 薄记忆（准度）：旗标 / 想法 / Task 可读 → 喂动机
B. ② refuse_guide 真三槽
C. ① navigate 出 motive；读记忆再判
D. ② 再收 plan_confirm / work_present
E. ③ M-cost 猫粮专项（compact/forget/预算）← **后置**
```

本期：**准确性第一**；省猫粮不挡 A–D。薄切片够喂动机即可。

**记忆柱详细 todo：** [`MEMORY_TODO.md`](./MEMORY_TODO.md)。

---

## 4. 成功怎么算「上一个台阶」

- 歧义荐股问句：少误硬拒、少误当纯聊天；软拒后动机对得上桶。  
- 同一会话：软拒→用户给想法→能接上验证，不断档。  
- 工程：新场景优先加 **pattern 槽 / 动机桶**，而不是堆特例 if。  
- 猫粮平台化：归 **M-cost** 专项验收，不作为本阶段上台阶门禁。

---

## 5. 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 三柱总纲：动机×模型、pattern、记忆/context |
