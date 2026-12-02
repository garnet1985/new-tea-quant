# 自动升级：设计初衷与方案选择

**状态：** P0–P2 已实施；推迟项见 [`docs/backlog/auto_upgrade/TODO.md`](../../../../../docs/backlog/auto_upgrade/TODO.md)  
**正式拍板摘要：** [`../DECISIONS.md`](../DECISIONS.md) DEC-03 起  
**相关：** [`../ARCHITECTURE.md`](../ARCHITECTURE.md)、[`../../core/orchestrator/README.md`](../../core/orchestrator/README.md)

本文只记「为什么、选了什么、故意不选什么」，不是任务列表。

**分期能力边界（勿混淆）：**

| 阶段 | 能力 |
|------|------|
| **P0** | 官网探测 + 下载 + handoff + 镜像骨架；**同契约 / 无破坏性 userspace 变更**时可自动升完并启动 |
| **P1** | 语意 plan + 双车道；**跨破坏性版本**（settings/hooks/补数）才算主矛盾收口 |
| **P2** | 产品 UX（探测 / 确认 / 进度页 / session） |

P0 alone ≠「任意跨版本自动升级已可用」——跨破坏性变更依赖发版写入的 `upgrade_plans/`。

---

## 1. 初衷

用户装好的 NTQ 应能：

1. 知道官网是否有新版本；
2. 下载官方包，在保留 `userspace/` 的前提下替换框架；
3. 把库表与 userspace 里依赖 core 契约的配置/代码，调整到新版本可运行的状态；
4. 再启动应用。

已落地：官网分发、updater handoff、语意 plan、产品 UX；编排仍在 `userspace/system/updater`，镜像 / DB migrate / plan 顺序见 §2。

约束（与仓库 0.x 纪律一致）：

- **不在运行时养兼容垫片**（旧 hooks / 旧 settings 双读）；
- **infra 不依赖 `ntq_external`**；官网协议用薄契约即可；
- 0.x 与日后大版本之间：**不承诺长期 API/库形态兼容**。

---

## 2. 主流程（已定）

```text
探测新版本（官网；响应含 version、zip、min_upgrade_from、可选校验和）
  → 下载前用响应里的 min_upgrade_from 拒绝过旧安装
  → 下载 zip 到 userspace 临时区并解压；写入续跑 marker（staging 路径等）
  → 【旧 updater】停服（pid/钩子；不依赖新版停服契约）
  → 备份当前 userspace/system/updater，再用新包覆盖
  → re-exec 新 updater（读 marker：跳过下载，从「镜像」续跑；失败可回滚到备份）
  → 按新版 managed_scope 镜像 core 等
  → 重装依赖（按现策略）
  → 执行本版窗口内的升级 plan（见 §4；P1）
  → 清除 marker / 成功态 → 启动 app
```

要点：

| 点 | 选择 | 理由 |
|----|------|------|
| 分发源 | 官网 version + zip | 与 Release 下载一致；git raw 不作生产主路径 |
| `min_upgrade_from` | **探测响应里必有**；包内 `system.json` 可再带一份作校验；当前地板 **0.6.1**（自 0.6.2 起可自动升） | 须在**下载前**拒绝，避免白下大包 |
| 写盘执行者 | 始终 `userspace/system/updater` | 避免覆盖正在执行的 `core/` |
| 停服时机 | **re-exec / 覆盖 updater 之前**，由**旧**进程完成 | 停服钩子不纳入跨版本兼容保证；避免「新 updater 停旧 app」契约漂移 |
| updater 世代 | 停服后备份 → 覆盖 → re-exec → 再镜像 | 升级算法会变；且覆盖失败可回滚 |
| 续跑 | staging / update 目录下 **marker**（或 install-state 字段） | 新进程识别「升级中途」，不重新下载 |
| 迁移时机 | **对用户开放业务 UI 之前**跑完 plan | 避免半新 core 对外服务；升级进度面例外见 §10 |
| UX / session 恢复 | 契约见 §10 | 进度面 ≠ 业务面 |

### 2.1 Handoff：备份、回滚、续跑

- **覆盖前**将现有 `userspace/system/updater` 拷到安全位置（如 `userspace/.ntq/update/updater-backup-<ts>/`）。
- **re-exec 失败**（起不来 / 立刻崩）：用备份恢复 updater，保留 staging 与 marker，提示人工或再次尝试；禁止留下「updater 已是新的但流程未接上」且无法回退的死态。
- **marker** 至少含：目标版本、staging 路径、已完成阶段（如 `downloaded` / `stopped` / `updater_replaced` / `mirrored`…）。新进程只从下一未完成阶段继续。
- 「失败可重入」= marker + 阶段幂等 + updater 可回滚；不是口头一句。

故意不做：静默无人确认的后台升级（产品确认流另议）；升级正确性绑定必须在线 AI。

---

## 3. 真正难的是什么

讨论后重新排序：

| 问题 | 难度判断 | 主策略 |
|------|----------|--------|
| 数据库表结构 + 历史补数 | 可控 | 官方 / 系统 data_key：**dirty 对齐新 schema（必要时重建）+ 按最新契约 renew**；不走 Drupal 式无限 `update_N` 链 |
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

适用：整表/整 **系统** `data_key` 的终态补数（可能数十分钟）。

反例：V1 加列后 fetch 20 分钟，V2 再加列又 20 分钟；跳两级不应变成 40 分钟。

- plan 里只声明意图，例如 `renew` 某 `update_key` / 系统 `data_key`；
- 跳级时对窗口内 slow 意图按 **coalesce_key 去重**；
- 表结构已是**新包终态**后，每个 key **只 renew 一次**（对最新 handler/schema）。

#### Coalesce 正确性前提（发版者责任）

Coalesce 成立当且仅当该步骤是**幂等的终态重算**（例如：按最新 schema dirty 重建或从上游 **整份重拉**，终态与「中间多跑几次同构 renew」一致）。

下列情况 **禁止** 依赖 coalesce，必须标 `non_coalesce: true`（仍排队）：

- 库内行级搬迁/转换（A→B 再 B→C，且不能靠上游重拉得到 C）；
- 任何「只补增量、依赖上一版迁移结果」的慢脚本。

后果：标错会在**跳级**时静默数据错误，单级升级往往测不出来。因此：

- 发版清单须审核每个 slow op 是否真是终态 renew；
- P1 要求具备 **「跳级执行 ≡ 逐级执行」** 的对比测试（至少覆盖 renew 与一条 `non_coalesce` 样例）。

#### Renew 范围（勿碰用户数据）

- 自动 renew **只覆盖系统 / 官方登记的 data_key（或等价白名单）**；
- **用户自定义 data_key、userspace 自定义表：默认不碰**（即使用了官方 handler 拉数，也不因升级自动 renew 用户键）；
- 越界风险：共享 handler ≠ 可以扫用户键。

### 4.3 版本窗口

- 官网探测响应与包内均可出现 **`min_upgrade_from`**；**以探测响应为准做下载前拒绝**，包内可作二次校验；
- 低于窗口：拒绝自动升级（提示先升中间版或重装）；
- 跨**大版本**：可不提供自动升级；新大版本线重新起算 plan，旧条目剪掉。

### 4.4 与「每版带脚本」的关系

承认：破坏性变更 → 发版成本就是写一条 plan。  
双车道只回答「跳级时怎么执行」，不取消「要带记录」。

---

## 5. 语意化 upgrade plan（非主线阻塞，但优先）

希望发版时写的是**意图模版**，而不是每次从零堆过程式代码。

- 每版一份（或多份按版本排序）声明：`id`、适用版本区间、`fast[]`、`slow[]`；
- 首批 op 宜小：settings 键操作、`renew_*`（系统键）、`run_python`（逃生舱）；
- 新需求再**累积**新 op 种类；未知 op → **失败停住**，不静默跳过；
- 与现有 `Updater.data_scripts` / post_upgrade：声明式走执行器；复杂逻辑进逃生舱或注册脚本。

**不做**构建期对纯键操作 fold / Fast smart-merge：键迁移逐步排队更稳，少一层「折叠器」正确性负担。

**要合并的是慢且终态的任务**（已由 Slow 车道承担）：例如跳级时多个版本都要 `renew` 同一系统 data_key → coalesce 后对该键 **只 renew 一次**；依赖重装等流水线级步骤本身也是整次升级跑一遍，不按中间版本逐步重装。

---

## 6. AI 的位置

- **不接入自动升级路径。** 正确性靠语意 plan + 双车道 + 产品确认流；不把概率性改写（含对用户 `strategy.py` 出 diff）挂进升级。
- 日常 Agent / 助理能力与升级编排无关，不在本文范围。

---

## 7. 方案对照（曾考虑过的路）

| 候选 | 结论 |
|------|------|
| Drupal 式无限 `hook_update_N` 养 DB | 放弃作主路径；官方表用 dirty + renew |
| 仅终态 schema/settings 推断跨级迁移 | 无法表达键搬家与中间语义；否 |
| 运行时兼容旧 API/settings | 违反 0.x 纪律；否 |
| 跳级时 merge 全部脚本成一条 / Fast 键操作 fold | Fast 否（逐步排队）；Slow 仅对**终态 renew**等按资源键合并；依赖重装等为流水线单次步骤 |
| 兼容窗口 + expand/contract 少写脚本 | 仍值得作**发版纪律**减少 plan 条数，但不代替「破了就要有记录」 |
| AI 负责跨级改 userspace / 升级期 strategy diff | 不做；升级路径不接入 AI |
| re-exec 后再停服 | 否；停服改到覆盖 updater 之前，由旧进程执行 |

---

## 8. 边界外（本文不覆盖）

- 具体 UI 文案与组件样式（实现时跟现有 FED 设计语言）；
- 官网 HTTP 字段的最终 JSON 草案（实施 P0 时定；须含 `min_upgrade_from`；infra 不依赖 `ntq_external` 实现）；
- userspace 自定义表 / 用户 data_key 的自动迁移与自动 renew。

---

## 9. 变更记录

| 日期 | 说明 |
|------|------|
| 2026-12-02 | 初稿：主流程、双车道、语意 plan、DB dirty、运行时零垫片 |
| 2026-12-02 | 补强：P0/P1 能力边界；探测响应含 min_upgrade_from；handoff 备份/回滚/marker；停服先于 re-exec；Slow coalesce 前提与跳级对比测；renew 仅系统键 |
| 2026-12-02 | §10：P2 产品 UX（入口 / confirm / session / 进度页挂载时机 / 完成回位） |
| 2026-12-02 | 明确升级路径不接入 AI（§6 / 方案对照） |
| 2026-12-02 | 明确不做 Fast 键操作 fold；合并仅 Slow 终态（renew 等）与流水线级依赖重装 |
| 2026-12-02 | Review 修补：Slow op_id 带目标版本；plan_ids 待 Slow 成功再写；settings 保后缀+备份+非字面量失败；sha256/包版本校验；upgrade.lock；runtime_manifest SSOT；run_apply 注入 PYTHONPATH |
| 2026-12-02 | Review2：sync_userspace 以 repo_root 优先；SKIP_SLOW 不标含 Slow 的 plan；Windows re-exec 前释锁；FORCE_* 跳过包版本校验；settings 走外置 userspace + 非字面量跳过不连坐 |
| 2026-12-02 | Review3：lock.release 幂等；POSIX 不预释锁；状态改为已实施 |

---

## 10. P2 产品 UX（已定）

目标：用户知道「有更新」、主动确认后开升，并在**可能很久的后半段**看到分步进度，避免误以为卡死而杀进程；升完回到原工作位置。

### 10.1 入口

- **Header 版本号：** 有新版本时轻提示（可点进更新确认）；探测失败保持安静，不弹错误打扰日常使用。
- **设置：** 可主动「检查 / 查看新版本」，再进入同一套确认 → 更新流。

### 10.2 确认（开始升级前）

- 用户点「开始更新」→ **必须 confirm**。
- Confirm 须明确：**会中断正在运行的任务**（回测 / 作业 / 连接等一并停）。
- 用户同意后：先**记下 session**（见 10.5），再触发编排（下载与后续仍由 userspace updater，不经半截 core import）。

### 10.3 切换期（短黑窗，不必硬撑旧 SPA）

停服 → 覆盖 updater → re-exec → 镜像新 core 等前半段，旧 FED/BFF 会断。  
**不要求**旧 SPA 会话活过 kill；可用 launcher / 极简「正在切换…」提示。此段应尽量短。

### 10.4 更新进度页（前提：新 BFF + 新 core 已 ready）

进度 UI **不是**「全部跑完再弹一次结果页」，也不是要求旧页扛过停服。

**挂载前提：** 新进程侧 **新 core 已镜像可用，且新 BFF 已能提供升级状态 API / 托管 FED**。

**用途：** 盖住此后**可能很久**、用户否则会误以为出错的步骤，例如：

- 额外依赖安装；
- DB / 语意 plan（Fast + Slow renew）等。

交互对齐安装向导：**分步可见、减少用户多余操作**（升级中勿引导去改设置 / 跑任务）。  
全功能业务 UI 仍须等 plan 成功收尾后再开放（与 §2「对用户开放业务 UI 之前跑完 plan」一致；进度面 ≠ 业务面）。

进度真源：`userspace/.ntq/update/` 下 marker / 阶段状态；FED 轮询或订阅 BFF，进程重启后续看同一状态。

### 10.5 Session 与完成

- Session 落 **userspace**（或与 install-state 同级的升级旁路），勿只靠 `localStorage`（端口/清缓存仍应能回）。内容宜薄：路由、策略 key、必要 UI 态。
- 升级完全成功后：**恢复到记下的位置**，并给一条「更新完成」类消息即可，不做额外仪式页。
- 失败：停留在可理解的错误态 + 可否重试 / 回滚提示（细节实现定）；不假装成功回业务页。

### 10.6 与编排的关系（实现约束）

```text
[旧 UI] 探测 → 确认（中断任务说明）→ 写 session → 触发 upgrade
  → 下载 / 停服 / handoff / 镜像 …（短黑窗）
  → 【新 BFF + 新 core ready】挂载更新进度页
  → 依赖安装 / plan（Fast·Slow）等长步骤（进度可见）
  → 清 marker / 成功 → 回 session + 完成提示
```

BFF 只做：非阻塞探测、触发、读进度/结果；**编排仍在 userspace updater**。

实现钩子：流水线在 `restored` 之后进入 `progress_ui`，可执行 ``NTQ_UPDATE_START_PROGRESS_UI_CMD``（Popen，不等待）以拉起新 BFF/FED 并打开 ``/update``。

产品路径默认（``Updater.ux.start`` / ``prepare_upgrade_child_env``，不覆盖已有 env）：

- ``NTQ_UPDATE_KILL_CMD`` → 调用 ``release_ui_listen_ports`` 停旧 UI
- ``NTQ_UPDATE_START_PROGRESS_UI_CMD`` → ``python launcher.py``（若 ``NTQ_UI_DEV`` 则带 ``-d``）
- ``NTQ_LAUNCHER_SKIP_INSTALL=1`` → 进度 launcher 不与流水线抢装依赖
- ``launch_ui_stack`` / ``_ui_entry_path``：marker 进行中则浏览器进 ``/update``
