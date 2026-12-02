# 自动升级：设计初衷与方案选择

**状态：** 已讨论定稿（实施清单见仓库 [`docs/backlog/auto_upgrade/TODO.md`](../../../../../docs/backlog/auto_upgrade/TODO.md)）  
**正式拍板摘要：** 写入同模块 [`../DECISIONS.md`](../DECISIONS.md) DEC-03 起  
**相关：** [`../ARCHITECTURE.md`](../ARCHITECTURE.md)、[`../../core/orchestrator/README.md`](../../core/orchestrator/README.md)

本文只记「为什么、选了什么、故意不选什么」。具体工程拆步见 backlog TODO，不在此重复成任务列表。

---

## 1. 初衷

用户装好的 NTQ 应能：

1. 知道官网是否有新版本；
2. 下载官方包，在保留 `userspace/` 的前提下替换框架；
3. 把库表与 userspace 里依赖 core 契约的配置/代码，调整到新版本可运行的状态；
4. 再启动应用。

已有能力（0.3.1 起）：`userspace/system/updater` 编排、`managed_scope` 镜像、CLI `u`、DB diff 骨架。缺口主要在：**官网分发主路径**、**updater 自举顺序**、**跨版本时 userspace/DB 怎么变**、以及（后置）UI。

约束（与仓库 0.x 纪律一致）：

- **不在运行时养兼容垫片**（旧 hooks / 旧 settings 双读）；
- **infra 不依赖 `ntq_external`**；官网协议用薄契约即可；
- 0.x 与日后大版本之间：**不承诺长期 API/库形态兼容**。

---

## 2. 主流程（已定）

```text
探测新版本（官网）
  → 下载 zip 到 userspace 临时区并解压
  → 用新包中的 updater 覆盖 userspace/system/updater，并 re-exec 新进程
  → 停服
  → 按新版 managed_scope 镜像 core 等
  → 重装依赖（按现策略）
  → 执行本版窗口内的升级 plan（见 §3）
  → 启动 app
```

要点：

| 点 | 选择 | 理由 |
|----|------|------|
| 分发源 | 官网 version + zip | 与 Release 下载一致；git raw 不作生产主路径 |
| 写盘执行者 | 始终 `userspace/system/updater` | 避免覆盖正在执行的 `core/` |
| updater 世代 | **先**用新包刷新 updater 再镜像 | 升级算法本身也可能变；整段用旧 updater 不安全 |
| 迁移时机 | **启动 app 之前**跑完 plan | 避免半新 core 对外服务 |
| UX / session 恢复 | 后置 | 不挡编排主线 |

故意不做：静默无人确认的后台升级（产品确认流另议）；升级正确性绑定必须在线 AI。

---

## 3. 真正难的是什么

讨论后重新排序：

| 问题 | 难度判断 | 主策略 |
|------|----------|--------|
| 数据库表结构 + 历史补数 | 可控 | 官方 handler 表：**dirty 对齐新 schema（必要时重建）+ 按最新契约 renew**；不走 Drupal 式无限 `update_N` 链 |
| userspace 与新 core 契约断裂（尤其 `settings.py`、hooks） | **主矛盾** | 每版带升级期变更记录；**运行时零垫片**；跳级靠窗口内重放，不靠终态猜 |

信息论约束（无法魔法消除）：

> 若既要**自动**改对 settings/契约，又允许**跳级**，则每个破坏性版本必须留下「这版改了什么」的记录。  
> 终态样例推不出「fees 曾经在 settings 里」。

能消除的是：**运行时双读**、**无限历史**（用 `min_upgrade_from` 剪枝）、**DB 长命令式链**（用 dirty + renew）。

---

## 4. 升级脚本与跨级：双车道

每版仍带变更描述（语意化 plan，见 §5）。跳级时：

### 4.1 Fast 车道（同步、排队、不 merge）

适用：settings 键搬迁/改名/删除、小范围文件改写、快 DDL、以及标明不可合并的步骤。

- 按版本号排序，**一个接一个**执行；
- 用稳定 `id` 做幂等（已跑过的跳过）；
- **不做运行时 smart-merge**（副作用与顺序敏感，合并易错）。

### 4.2 Slow 车道（意图、按资源合并）

适用：整表/整 `data_key` 补数（可能数十分钟）。

反例：V1 加列后 fetch 20 分钟，V2 再加列又 20 分钟；跳两级不应变成 40 分钟。

- plan 里只声明意图，例如 `renew` 某 `update_key` / `data_key`；
- 跳级时对窗口内 slow 意图按 **coalesce_key 去重**；
- 表结构已是**新包终态**后，每个 key **只 renew 一次**（对最新 handler/schema）。

不能用一次 fetch 代替的变换（极少）：标 `non_coalesce`，仍走排队。

### 4.3 版本窗口

- `system.json`（或等价）提供 **`min_upgrade_from`**；
- 低于窗口：拒绝自动升级（提示先升中间版或重装）；
- 跨**大版本**：可不提供自动升级；新大版本线重新起算 plan，旧条目剪掉。

### 4.4 与「每版带脚本」的关系

承认：破坏性变更 → 发版成本就是写一条 plan。  
双车道只回答「跳级时怎么执行」，不取消「要带记录」。

---

## 5. 语意化 upgrade plan（非主线阻塞，但优先）

希望发版时写的是**意图模版**，而不是每次从零堆过程式代码。

- 每版一份（或多份按版本排序）声明：`id`、适用版本区间、`fast[]`、`slow[]`；
- 首批 op 宜小：settings 键操作、`renew_*`、`run_python`（逃生舱）；
- 新需求再**累积**新 op 种类；未知 op → **失败停住**，不静默跳过；
- 与现有 `Updater.data_scripts` / post_upgrade：声明式走执行器；复杂逻辑进逃生舱或注册脚本。

构建期对「纯键操作」做 fold 仅作可选优化，语义仍等于顺序折叠——**不是**另一套升级理论。

---

## 6. AI 的位置

- **不适合**做无人值守、必须幂等的机械改写（settings 键迁移等）；
- **可选**（后置）：对用户 `strategy.py` 等开放逻辑出 diff，人确认后应用；失败不阻断「框架已升到新版本」。

---

## 7. 方案对照（曾考虑过的路）

| 候选 | 结论 |
|------|------|
| Drupal 式无限 `hook_update_N` 养 DB | 放弃作主路径；官方表用 dirty + renew |
| 仅终态 schema/settings 推断跨级迁移 | 无法表达键搬家与中间语义；否 |
| 运行时兼容旧 API/settings | 违反 0.x 纪律；否 |
| 跳级时 merge 全部脚本成一条 | Fast 否；Slow 仅按资源键合并意图 |
| 兼容窗口 + expand/contract 少写脚本 | 仍值得作**发版纪律**减少 plan 条数，但不代替「破了就要有记录」 |
| AI 负责跨级改 userspace | 不作正确性真源 |

---

## 8. 边界外（本文不覆盖）

- UI 文案、确认按钮、进度条、升级后 session 恢复；
- 官网 HTTP 字段的最终 JSON 草案（实施 P0 时另定，须保持 infra 不依赖 `ntq_external` 实现）；
- userspace 自定义表的自动迁移（升级器默认不碰）。

---

## 9. 变更记录

| 日期 | 说明 |
|------|------|
| 2026-12-02 | 初稿：主流程、双车道、语意 plan、DB dirty、运行时零垫片 |
