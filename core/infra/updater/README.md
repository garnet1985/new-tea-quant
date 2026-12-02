# Updater（`infra.updater`）

**模块：** `infra.updater` · **版本：** `0.1.2`

**最低支持核心版本：** `>=0.5.0`

## 简介

NTQ 的升级域编排：官网探测与 zip 下载、userspace updater handoff、managed_scope 镜像、DB 迁移、语意 upgrade plan、产品 UX（探测 / 确认 / 进度 / session）。编排运行时从 `userspace/system/updater` 执行，避免覆盖正在跑的 `core/`。

## 适用场景

- CLI `python cli.py u` / `userspace/system/updater/upgrade_entry.py` 触发升级
- Header / 设置「检查更新」→ confirm → `/update` 进度页
- 发版写入 `upgrade_plans/*.yaml` 做跨破坏性版本变更

## 模块依赖

- `infra.utils`：通用工具（重装依赖等）

## 设计初衷

- **要解决的问题：** 安装与升级分域；已装环境可在保留 `userspace/` 的前提下原地升到新版。
- **明确不做：** 运行时旧 API / settings 双读垫片；升级路径接 AI；自动 renew 用户 data_key。

## 相关文档

- [用户指南](./docs/USER_GUIDE.md)
- [公开 API](./API.md)
- [架构](./docs/ARCHITECTURE.md)
- [决策](./docs/DECISIONS.md)
- [自动升级设计说明](./docs/notes/auto_upgrade_design.md)
- [语意 plan](./upgrade_plans/README.md)
- [术语表](./glossary.yaml)
- [快速开始](./QUICKSTART.md)
