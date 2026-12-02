# infra.updater — 设计与决策

**模块：** `infra.updater` · **版本：** `0.1.2`（含自动升级 P0–P2）

**最低支持核心版本：** `>=0.5.0`

本文记录 infra.updater 模块的设计目标、方案思路与拍板决策。
相关：[ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 设计目标

负责**升级域**的编排（升级源码 + 扩展点 + 产品 UX），与安装域（`infra.setup`）零逻辑交叉。升级运行时须能在 core 被覆盖替换的过程中存活并继续执行；core `0.x` 阶段公开面稳定性不超过 `beta`。

## 方案与思路

- **模块边界：** 只做升级编排，安装归 `infra.setup`，两模块零逻辑交叉。
- **运行时位置：** 运行时从 `userspace/system/updater` 的拷贝执行——core 在 managed_scope 内会被覆盖。
- **入口：** `Updater` Facade 暴露 data_scripts / post_upgrade / runtime / ux；不提供 `Updater.upgrade.run()`（不能从当前 core import 跑镜像中的流水线）。
- **CLI：** 镜像后子进程入口为 `-m core.infra.updater.core.post_upgrade`；升级触发走 `upgrade_entry` / `cli u`。
- **空注册表：** post-upgrade 跳过不报错（测试可 clear；生产有内置 sync）。

具体拍板见下文 DEC-01 起。自动升级长文见 [notes/auto_upgrade_design.md](./notes/auto_upgrade_design.md)；主线完成后的推迟项见 [`docs/backlog/auto_upgrade/TODO.md`](../../../../docs/backlog/auto_upgrade/TODO.md)。

---

## DEC-01：模块边界与 Facade 形态

| 决策 | 选择 | 理由 |
|------|------|------|
| 模块边界 | 升级域；安装归 infra.setup | 两模块零逻辑交叉 |
| 运行时位置 | `userspace/system/updater` 拷贝 | core 在 managed_scope 内会被覆盖 |
| 入口 | `Updater` Facade：data_scripts / post_upgrade / runtime / ux | 对齐 CORE_MODULE_STANDARDS |
| 不提供 | `Updater.upgrade.run()` | 不能从当前 core import 跑镜像中的流水线 |
| CLI | `-m core.infra.updater.core.post_upgrade` | 镜像后子进程入口 |
| 空注册表 | post-upgrade 跳过不报错 | 测试可 clear；生产有内置 sync |
| 公开稳定性 | 最高 `beta` | core `0.x` |

## DEC-02：0.x 形态与后续重做范围

**是什么：** 自动升级主路径（官网探测、handoff、语意 plan、产品 UX）已落地；Facade 仍为 `beta`。orchestrator 内部与 migrate CLI 产品化仍可在不大改公开契约下迭代。

**为什么这样：** core `0.x` 允许重做流水线细节（下载校验、Slow 子进程化、保留策略等），但手写盘执行者与 Facade 边界已定（DEC-03～06）。

**放弃了什么：** 本轮不做 migrate CLI 深度 redesign、不把 orchestrator 再拆成第二套公开 Facade。

**影响：** 新扩展优先走 `data_scripts` / `post_upgrade` / `ux`；orchestrator 内部大改须同步 userspace 拷贝与 DEC 追加；推迟项见 backlog `auto_upgrade`。

---

## DEC-03：自动升级主路径与 updater handoff

**是什么：** 生产升级以**官网**版本探测 + zip 为准；探测响应含 `version`、zip、**`min_upgrade_from`**（下载前拒绝）、可选校验和。写盘编排仍在 `userspace/system/updater`。顺序：**下载/解压 + marker → 旧进程停服 → 备份 updater → 覆盖新 updater → re-exec（按 marker 续跑）→ 镜像 → 依赖 → plan → 启动**。re-exec 失败可回滚到备份 updater。

**为什么这样：** 与官方 Release 一致；升级算法会变；停服钩子不承诺跨版本，须由旧进程在替换 updater 前停服；覆盖前无备份会陷入死态；`min_upgrade_from` 只在 zip 内会导致白下载。

**放弃了什么：** git raw/zip 生产主路径；re-exec 后再停服；无备份覆盖 updater；仅包内携带 `min_upgrade_from` 做下载前判断；**对用户开放业务 UI 之前**未跑完 plan（升级**进度面**可在新 BFF+core ready 后挂载，见 DEC-06）；运行时旧 API/settings 双读垫片。

**影响：** 改 orchestrator 顺序与下载源；官网契约与 `system.json` 对齐 `min_upgrade_from`；infra 不 import `ntq_external` 实现。P0 仅保证同契约骨架；跨破坏性版本见 DEC-04 / P1。细节见 [notes/auto_upgrade_design.md](./notes/auto_upgrade_design.md)。

---

## DEC-04：跨级脚本双车道（Fast 排队 / Slow 合并）

**是什么：** 每个破坏性版本带升级变更记录。跳级时：**Fast** 按版本**排队**、不 merge；**Slow** 仅对**幂等终态重算**（系统/官方 data_key 的 renew）按 `coalesce_key` 去重后各跑一次；库内搬迁/转换必须 `non_coalesce`。自动 renew **不碰**用户 data_key / userspace 自定义表。官方表 dirty + renew 为主路径。要求「跳级 ≡ 逐级」对比测试。大版本可不自动跨升；窗口外 plan 剪枝。

**为什么这样：** Fast 有副作用不能乱 merge；终态 renew 可合并省时间，但误标 coalesce 会在跳级静默坏数据；共享 handler ≠ 可扫用户键。

**放弃了什么：** Fast smart-merge / 纯键 fold；对非终态变换做 coalesce；自动 renew 用户数据；用终态猜测全部历史；升级路径接入 AI（含 strategy diff）。合并只用于 Slow 终态（如 renew）与流水线级一次性步骤（如依赖重装）。

**影响：** 语意 plan + 幂等日志；发版审核 slow 标注；见 design note §4。

---

## DEC-05：语意化 upgrade plan 优先于过程式脚本

**是什么：** 发版优先写声明式 plan（`fast[]` / `slow[]` op）；语汇可随需求累积。不够用时用 `run_python` 或现有 `data_scripts` 作逃生舱。未知 op 失败即停。

**为什么这样：** 降低每版脚本心智与审阅成本，且不堵 P0 主线（可先最小 op 集）。

**放弃了什么：** 强制每版只手写大段过程式代码作为唯一形式。

**影响：** plan 格式与执行器落在 updater；不做 Fast 键操作 fold。

---

## DEC-06：自动升级产品 UX（P2）

**是什么：** Header / 设置入口提示新版本 → 用户 confirm（须说明会中断运行中任务）→ 记 session（userspace，勿只靠 localStorage）→ 触发 userspace updater。停服/handoff 为短黑窗，不硬撑旧 SPA。**新 BFF + 新 core ready 之后**挂载对齐安装的分步进度页，专门盖住依赖安装、DB/语意 plan 等长步骤；全功能业务 UI 仍须 plan 成功后再开放。完成后回 session + 完成提示。BFF 只做探测 / 触发 / 读进度；编排不进半截 core。

**为什么这样：** 长步骤无可见进度易被用户当故障杀掉；进度面须由新进程提供，旧 SPA 扛不过 kill；session 跨重启才能回到工作位置。

**放弃了什么：** 静默后台升完再弹结果；仅 localStorage 记导航；业务面与进度面同时开放半新 core；升级期挂 AI 辅助改写。

**影响：** BFF `update` API + FED Header/设置/更新页；流水线须在新 BFF 可服务后把长步骤进度写出供轮询。细节见 design note §10。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [自动升级设计说明](./notes/auto_upgrade_design.md)
- [自动升级状态 / 推迟项](../../../../docs/backlog/auto_upgrade/TODO.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)