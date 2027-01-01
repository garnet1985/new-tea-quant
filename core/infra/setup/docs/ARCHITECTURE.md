# Setup — 架构

**模块：** `infra.setup` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

## 职责与边界（结论）

`infra.setup` 是安装域：判断是否需要安装、跑步骤流水线、生产 userspace 模板 zip、演示包导入/导出、UI/CLI 安装编排。
**核心设计：** setup 全权管理安装；CLI 只调用 `Setup` 门面。冷启动（`install.py` / `launcher.py` / Docker zip）不依赖 argparse CLI。

**In scope：** venv、依赖、userspace 初始化、演示数据导入/导出（目录 `userspace/system/.ntq/packages/{demo|member|full}/`；导入前可从官网拉 zip）、安装状态、产物 zip 的**生产逻辑**  
**Out of scope：** 应用升级（见 `infra.updater`）；官网静态包托管（见站点 `ntq_data`）；用户策略/打标命令

## 架构图

```text
core/infra/setup/
  setup.py / contracts.py
  core/
    orchestrator.py       # 唯一编排：协调 steps + 全局状态（CLI/UI 入口）
    shared/               # env / install_runtime / meta / progress / trace / license / session …
    steps/                # 各安装步骤 + 步骤内产物工厂
      init_userspace/assets/   # userspace.zip 模板
      import_data/export/      # 演示包导出（原 scripts/init_data）

userspace/system/.ntq/packages/{demo|member|full}/  # 演示包（导出/下载）
.ntq/setup-runtime.json                      # CLI 与 UI 向导共用的完成态（isReady）
.ntq/install-state.json                      # 依赖指纹 / cliRuntime / uiRuntime
```

```text
Setup
  ├── env        → shared.env.NewTeaQuantSetup
  ├── runtime    → orchestrator + shared.install_runtime / setup_session / install_progress
  ├── artifacts  → steps.init_userspace.package / steps.import_data.export
  ├── meta       → shared.meta_loader
  ├── trace      → shared.trace_events.SetupTrace
  ├── license    → shared.license_acceptance
  └── types      → contracts
```

```mermaid
flowchart TB
  subgraph callers [Callers]
    InstallPy[install.py / launcher.py]
    CliBff[CLI / BFF platform/setup]
  end

  subgraph facade [Setup Facade]
    Env[env]
    Runtime[runtime]
    Artifacts[artifacts]
    Meta[meta]
    Trace[trace]
    License[license]
  end

  subgraph core [core/]
    Orch[orchestrator.py]
    Shared[shared/]
    Steps[steps/]
  end

  subgraph infra [infra deps]
    PC[project_context]
    Prog[progress]
    Tr[trace]
    Ut[utils]
  end

  subgraph entry [组装点非 setup 依赖]
    Ext[ntq_external.setup_bridge]
    DMBridge[data_manager.setup_bridge]
  end

  InstallPy --> facade
  CliBff --> facade
  InstallPy -.->|注入 fetcher| Ext
  CliBff -.->|注入 fetcher| Ext
  InstallPy -.->|注入 data session| DMBridge
  CliBff -.->|注入 data session| DMBridge
  Ext -.->|PackageFetcher| Runtime
  DMBridge -.->|DataSessionProvider| Runtime
  Env --> Shared
  Runtime --> Orch
  Runtime --> Shared
  Artifacts --> Steps
  Meta --> Shared
  Trace --> Shared
  License --> Shared
  Orch --> Shared
  Orch --> Steps
  Steps --> Shared
  Shared --> Prog
  Shared --> PC
  Shared --> Tr
  Steps --> Ut
```

## 主路径

冷启动时还没有可用的命令行，甚至还没有虚拟环境。`install.py` 和安装向导都只调 `Setup`，不走升级流程。

```mermaid
sequenceDiagram
  participant Entry as install.py 或向导
  participant Setup
  participant Disk
  Entry->>Setup: 开始安装
  Setup->>Disk: 读 setup-runtime.json
  alt 已经装好
    Setup-->>Entry: 跳过
  else 还没装好
    Entry->>Setup: 注入拉包和导表
    Setup->>Setup: 同意条款后建目录、装依赖、配数据库
    opt 要演示数据
      Setup->>Setup: 用本地 zip，没有再去拉
    end
    Setup->>Disk: 写入 isReady
  end
```

命令行和向导写的是同一份完成标记。拉官网包和往库里导表都不写死在这里，由启动入口注入。没有注入时，这两步会明确报错，其余步骤仍可跑。

## 相关文档

- [API.md](../API.md)
- [安装失败 Trace 排障（TODO）](./notes/INSTALL_TRACE_TODO.md)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)