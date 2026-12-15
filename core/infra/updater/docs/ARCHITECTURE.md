# Updater — 架构

**模块：** `infra.updater` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

应用升级编排源码、DB 数据脚本注册表、post-upgrade 收尾、产品 UX；运行时从 `userspace/system/updater` 执行。

---

## 职责与边界（结论）

**负责**

- `Updater.data_scripts`：按 action_id 注册 / 运行 DB 迁移单步脚本
- `Updater.post_upgrade`：升级后收尾动作注册与 `run`
- `Updater.runtime.sync_orchestrator`：将编排源码同步到 userspace（CLI `pu` / Setup 打包）
- `Updater.ux`：探测 / 状态 / session / 触发升级（编排仍走 userspace 子进程）
- orchestrator：官网 zip、handoff、managed_scope 镜像、语意 `upgrade_plans`

**不负责**

- 首次安装、安装 wizard、`needs_install`（`infra.setup`）
- 从当前 core 进程直接跑完整升级流水线（镜像内 userspace updater 子进程执行）
- migrate CLI 深度产品化（见 [DEC-02](./DECISIONS.md#dec-02预生产形态与后续重做范围)）

**依赖方向**

- 允许：`infra.utils`（重装依赖等）
- 禁止（常态）：包根 / Facade / 注册表路径不 import `core.modules`
- **升级期豁免：** userspace 内 `orchestrator/upgrade_plan.py` 的 Slow `renew_*` 可 `import DataSourceManager`（须 `PYTHONPATH=repo_root`；择机子进程化收回）

---

## 模块结构图

```text
core/infra/updater/
├── updater.py              # Facade Updater
├── contracts.py            # 注册表类型 / PostUpgradeRunResult
├── upgrade_plans/          # 发版语意 plan（YAML）
├── core/
│   ├── db/registry.py      # DataScriptRegistry
│   ├── post_upgrade/       # registry + runner + 内置 actions
│   ├── upgrade_ux.py       # Updater.ux 实现
│   ├── orchestrator/       # 升级流水线源码（userspace 镜像内跑）
│   └── orchestrator_sync.py
├── __test__/
└── docs/
```

---

## 架构图

```mermaid
flowchart TB
  subgraph callers [调用方]
    DevCLI[devcli pu / cli u]
    BFF[BFF /api/v1/update]
    DBPlan[infra.db plan_executor]
    PU[userspace post_upgrade 子进程]
  end

  subgraph facade [updater.py]
    U[Updater]
    DS[data_scripts]
    PG[post_upgrade]
    RT[runtime]
    UX[ux]
  end

  subgraph core [core/]
    DReg[db/registry]
    PReg[post_upgrade/registry]
    PRun[post_upgrade/runner]
    Sync[orchestrator_sync]
    Orch[orchestrator/]
    UxImpl[upgrade_ux]
  end

  DevCLI --> RT
  DevCLI --> UX
  BFF --> UX
  UX --> UxImpl
  UxImpl --> Orch
  RT --> Sync
  Sync --> Orch
  DBPlan --> DS
  DS --> DReg
  DevCLI --> PG
  PG --> PReg
  PG --> PRun
  PU --> PRun
```

## 主路径

升级程序先被拷到 `userspace/system/updater`，再由那个拷贝接着跑。当前这份程序正在被换掉，不能在自己进程里把流水线跑完。

```mermaid
sequenceDiagram
  participant User as 界面或命令行
  participant UX as Updater.ux
  participant Copy as userspace 里的升级程序
  participant Disk
  User->>UX: 确认升级
  UX->>Copy: 启动独立进程
  Copy->>Disk: 从官网下载并解压
  Copy->>Copy: 停掉当前服务
  Copy->>Disk: 先备份，再换上新的升级程序
  Copy->>Copy: 用新程序继续
  Copy->>Disk: 换框架、装依赖、跑数据脚本
  Copy-->>User: 完成后回到原来的页面
```

下载前会看官网给出的最低可升级版本，太旧就拒绝，避免白下一个用不上的包。换升级程序之前先备份，换完起不来可以回到备份。数据脚本里，有副作用的步骤按版本排队；只有可以重算到同一终态的步骤才会合并成一次。

---

## 相关文档

- [API.md](../API.md)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
- [自动升级设计说明](./notes/auto_upgrade_design.md)
- [orchestrator 约定](../core/orchestrator/README.md)
