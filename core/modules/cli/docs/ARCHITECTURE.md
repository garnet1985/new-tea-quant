# CLI — 架构

**模块：** `modules.cli` · **版本：** `0.4.5`

**最低支持核心版本：** `>=0.5.0`

双入口命令行门面（Facade：对外统一入口类 `Cli`）：用户侧与开发侧分入口，共享命令行参数（argv）脚手架；业务处理函数留在各自包内，不对外导出。词条见 [glossary.yaml](../glossary.yaml)。

---

## 职责与边界（结论）

**负责**

- 对外唯一入口类 `Cli`，命名空间：`user` / `dev` / `shared`
- 仓库根入口脚本 `cli.py` / `devcli.py` 分发到门面类
- user / dev 各自的短别名与命令注册表
- 用户侧虚拟环境 / 安装的启动前检查（bootstrap）
- 从模板新建策略 / Tag（`cli.py -n` → 薄封装 `Strategy`/`Tag.scaffold_from_template`）
- 临时文件清理（`dev/scripts/temp_cleanup`）

**不负责**

- 具体业务动作的实现（交给 `infra.setup`、`infra.updater`、各业务模块等）
- 把 `user/`、`dev/`、`shared/` 作为跨模块公开 import 面（设置页清理走 `Cli.dev.run_temp_cleanup`）
- 合成单一 CLI 二进制（见 [DECISIONS.md](./DECISIONS.md)）

---

## 模块结构图

```text
core/modules/cli/
├── cli.py                 # 门面类 Cli 定义
├── __init__.py            # 仅导出 Cli
├── API.md
├── QUICKSTART.md
├── glossary.yaml
├── module_info.yaml
├── user/                  # 用户 CLI 实现（非公开 import）
│   ├── handlers.py / main.py / list_catalog.py …
│   └── __test__/
├── dev/                   # 开发 CLI 实现（非公开 import）
│   ├── scripts/           # py311 / pack / temp_cleanup …
│   └── __test__/
├── shared/                # 共用 argv 脚手架
├── __test__/              # 公开 API（test_api.py）
└── docs/
```

仓库根：`cli.py` → `Cli.user`；`devcli.py` → `Cli.dev`。

---

## 架构图

```text
cli.py / devcli.py
        │
        ▼
   Cli（门面 / Facade）
   ├── user  → UserNamespace → UserBootstrap / UserRunner → user/*
   ├── dev   → DevNamespace  → DevRunner → dev/*
   └── shared → SharedNamespace（argv 展开 / help / 别名）；CliEnv（环境旗标）
```

```mermaid
flowchart LR
  cli_py[cli.py] --> CliUser[Cli.user]
  devcli_py[devcli.py] --> CliDev[Cli.dev]
  CliUser --> UserRunner
  CliDev --> DevRunner
  CliUser --> Shared[Cli.shared]
  CliDev --> Shared
```

---

## 数据流（若有）

```text
argv
  → Cli.shared.expand_argv（短别名 / 默认 version）
  → user 或 dev 的 argparse / runner
  → handler（业务侧）
  → 退出码 int
```

---

## 依赖（结论）

与 `module_info.yaml` 对齐（此处摘要）：

- `infra.project_context` / `job_pipeline` / `db` / `trace` / `setup` / `updater` / `cmd_layout` / `utils`
- 业务：`strategy` / `tag` / `data_*` / `indicator` / `series_relation` / `agent`
- 开发侧：`infra.utils`（`Utils.process`）、`BacktestEngine.Bench`（`be_perf_*`）；UI 端口经 `ProjectContext.config`（`ui.json`）

---

## 相关文档

- [用户指南](./USER_GUIDE.md)
- [README](../README.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
- [快速开始](../QUICKSTART.md)
- [决策](./DECISIONS.md)
