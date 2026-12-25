# 文档索引

**主文档与教程请优先访问官网 [new-tea.cn](https://new-tea.cn)。** 以下为仓库内 Markdown，便于离线查阅。

配置约定见模块文档（如 [`project_context`](../core/infra/project_context/README.md)）与 `core/default_config/` JSON；不再在仓库根 `docs/` 单独维护配置专题。

## 怎么用

用户怎么用写在知识库，白话：

- [如何编写策略](../core/modules/ntq_knowledge/wiki/wiki/strategy/write_strategy.md)
- [创建标签](../core/modules/ntq_knowledge/wiki/wiki/create_tag.md)
- [怎么更新行情](../core/modules/ntq_knowledge/wiki/wiki/ops/renew_data.md)
- [PostProcess 模块](../core/modules/post_process/README.md)
- [演示后处理（ntq_demo）](../userspace/modules/ntq_demo/README.md)

## Docker

- [Docker 运行说明](docker.md)（`Dockerfile` / `docker-compose.yml` 在仓库根目录）

## CI

- [ci/README.md](../ci/README.md) — Workflow 专用验收脚本（如冷启动冒烟）；与 `devcli` / `JobPipeline` 分开

## UI / BFF

- [`core/ui/`](../core/ui/README.md)：工作台前端（`fed/`：React）
- [`core/bff/`](../core/bff/README.md)：Flask BFF（HTTP 编排；可托管 FED build）
- 启动优先根目录 `python launcher.py`（见根 README）

## 模块索引（`core/modules/`）

- **核心引擎：** [strategy](../core/modules/strategy/README.md)、[backtest_engine](../core/modules/backtest_engine/README.md)、[cli](../core/modules/cli/README.md)
- **数据：** [data_manager](../core/modules/data_manager/README.md)、[data_source](../core/modules/data_source/README.md)、[data_contract](../core/modules/data_contract/README.md)
- **分析：** [analysis](../core/modules/analysis/README.md)、[indicator](../core/modules/indicator/README.md)、[market_rules](../core/modules/market_rules/README.md)、[series_relation](../core/modules/series_relation/README.md)、[tag](../core/modules/tag/README.md)
- **Agent：** [agent](../core/modules/agent/README.md)
- **后处理：** [post_process](../core/modules/post_process/README.md)

## 用户空间自定义模块（`userspace/modules/`）

- **`modules.ntq_external`**（`package: custom` / `group: official`）：官网客户端（会员 AI / 反馈 / 数据包）。源码不在 git 树内跟踪，随安装包 [`userspace.zip`](../core/infra/setup/core/steps/init_userspace/assets/userspace.zip) 下发（维护者用 `devcli.py pu` 打包）。机制见 [user_extensibility/DESIGN.md](backlog/user_extensibility/DESIGN.md)。本地安装后路径为 `userspace/modules/ntq_external/`。

## 维护者入口

- `python devcli.py -h`（pack / 检查等）；CI 专用脚本见 [`ci/README.md`](../ci/README.md)

## 架构与设计

- [项目概览](project_overview.md)
- [核心模块标准](../CORE_MODULE_STANDARDS.md)（模块规则：结构 / 测试 / 版本 / Facade 等）
- **文档 SSOT：** [模块文档规范](module-doc-standard.md)（格式 / 放置 / 章节）
- [模块文档模板](doc_templates/module/)（与真实模块同结构；整棵 copy + 填 `<xxx>`）
- 模块文档就近：`core/infra/*`、`core/modules/*` 等各模块根目录 `README.md` / `API.md` 与 `docs/`

## Backlog

- [docs/backlog/](./backlog/README.md) — 未完成 / 有意推迟（模块清理、Agent 步数、Agent 未竟项、模块可扩展性）
- 自动升级设计：[updater notes](../core/infra/updater/docs/notes/auto_upgrade_design.md)

## 归档

- 历史根 README 归档已移除（请以仓库根 `README.md` 与模块文档为准）

## 变更记录

- 仓库根目录 [CHANGELOG.md](../CHANGELOG.md)
