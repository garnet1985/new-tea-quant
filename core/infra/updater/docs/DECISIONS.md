# infra.updater — 设计与决策

**模块：** `infra.updater` · **版本：** `0.1.1`

**最低支持核心版本：** `>=0.5.0`

本文记录 infra.updater 模块的设计目标、方案思路与拍板决策。
相关：[ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 设计目标

负责**升级域**的编排（升级源码 + 扩展点），与安装域（`infra.setup`）零逻辑交叉。升级运行时须能在 core 被覆盖替换的过程中存活并继续执行；core `0.x` 阶段公开面稳定性不超过 `beta`。

## 方案与思路

- **模块边界：** 只做升级编排，安装归 `infra.setup`，两模块零逻辑交叉。
- **运行时位置：** 运行时从 `userspace/system/updater` 的拷贝执行——core 在 managed_scope 内会被覆盖。
- **入口：** `Updater` Facade 暴露 data_scripts / post_upgrade / runtime；不提供 `Updater.upgrade.run()`（不能从当前 core import 跑镜像中的流水线）。
- **CLI：** 镜像后子进程入口为 `-m core.infra.updater.core.post_upgrade`。
- **空注册表：** post-upgrade 跳过不报错（测试可 clear；生产有内置 sync）。

具体拍板见下文 DEC-01 起。自动升级长文（初衷、对照、双车道细节）见 [notes/auto_upgrade_design.md](./notes/auto_upgrade_design.md)；实施清单见仓库 [`docs/backlog/auto_upgrade/TODO.md`](../../../../docs/backlog/auto_upgrade/TODO.md)。

---

## DEC-01：模块边界与 Facade 形态

| 决策 | 选择 | 理由 |
|------|------|------|
| 模块边界 | 升级域；安装归 infra.setup | 两模块零逻辑交叉 |
| 运行时位置 | `userspace/system/updater` 拷贝 | core 在 managed_scope 内会被覆盖 |
| 入口 | `Updater` Facade：data_scripts / post_upgrade / runtime | 对齐 CORE_MODULE_STANDARDS |
| 不提供 | `Updater.upgrade.run()` | 不能从当前 core import 跑镜像中的流水线 |
| CLI | `-m core.infra.updater.core.post_upgrade` | 镜像后子进程入口 |
| 空注册表 | post-upgrade 跳过不报错 | 测试可 clear；生产有内置 sync |
| 公开稳定性 | 最高 `beta` | core `0.x` |

## DEC-02：预生产形态与后续重做范围

**是什么：** 当前 updater 满足「同步编排到 userspace + 注册表扩展点 + post-upgrade 收尾」；**未**作为日常生产升级主路径全面收口。

**为什么这样：** core `0.x` 允许在不大改 Facade 契约的前提下重做 `core/orchestrator` 内部流水线（下载、镜像替换、migrate CLI 产品化等）。

**放弃了什么：** 本轮不做 migrate CLI 深度 redesign、不把 orchestrator 再拆成第二套公开 Facade。

**影响：** 文档与测试保持现有覆盖；新功能优先走 `data_scripts` / `post_upgrade` 注册表；orchestrator 内部大改须同步 userspace 拷贝与 DEC 追加。

---

## DEC-03：自动升级主路径与 updater handoff

**是什么：** 生产升级以**官网**版本探测 + zip 为准；写盘编排仍在 `userspace/system/updater`。下载解压后，**先**用新包中的 orchestrator 覆盖该目录并 **re-exec**，再停服、镜像 `managed_scope`、装依赖、跑升级 plan，**最后**再启动 app。提供应用级 `min_upgrade_from`；过旧安装拒绝自动升级。

**为什么这样：** 与官方 Release 一致；升级算法本身会变，不能整段只用旧 updater；迁移必须在对外服务前完成。

**放弃了什么：** 以 git raw/zip 为生产主路径；先启动 app 再跑迁移；运行时旧 API/settings 双读垫片。

**影响：** 改 `orchestrator` 流水线顺序与下载源；`system.json`（或等价）增加 `min_upgrade_from`；infra 只依赖薄官网契约，不 import `ntq_external` 实现。细节见 [notes/auto_upgrade_design.md](./notes/auto_upgrade_design.md)。

---

## DEC-04：跨级脚本双车道（Fast 排队 / Slow 合并）

**是什么：** 每个破坏性版本带升级变更记录。跳级时：**Fast**（settings/代码/快步骤）按版本**排队**执行、不 merge；**Slow**（补数/refetch）只声明意图，按 `coalesce_key`（`update_key` 或 `data_key`）去重后，对**最新** schema/handler **各跑一次**。官方 handler 表以 dirty 对齐新 schema（必要时重建）+ renew 为主，不以 Drupal 式长 `update_N` 链为主路径。大版本可不自动跨升；窗口外 plan 剪枝。

**为什么这样：** 键搬家等有序副作用不能猜、不能乱 merge；整表补数跳级不应线性叠加耗时。运行时保持单契约，兼容只发生在升级期。

**放弃了什么：** 跳级时对 Fast 做 smart-merge；用终态 settings/schema 推断全部历史；以 AI 无人值守保证改写正确。

**影响：** 引入语意化 upgrade plan 与幂等日志；Slow 对接数据 renew 入口；发版成本 = 破了就写一条 plan。见 design note §3–§5。

---

## DEC-05：语意化 upgrade plan 优先于过程式脚本

**是什么：** 发版优先写声明式 plan（`fast[]` / `slow[]` op）；语汇可随需求累积。不够用时用 `run_python` 或现有 `data_scripts` 作逃生舱。未知 op 失败即停。

**为什么这样：** 降低每版脚本心智与审阅成本，且不堵 P0 主线（可先最小 op 集）。

**放弃了什么：** 强制每版只手写大段过程式代码作为唯一形式。

**影响：** plan 格式与执行器落在 updater；构建期 fold 纯键操作仅可选优化，语义仍等于顺序折叠。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [自动升级设计说明](./notes/auto_upgrade_design.md)
- [实施 TODO](../../../../docs/backlog/auto_upgrade/TODO.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)