# Updater — 用户指南

**模块：** `infra.updater` · **版本：** `0.1.2`

**最低支持核心版本：** `>=0.5.0`

NTQ 升级流程编排——原地升级：替换源码、跑数据库迁移、收尾。  
相关：[README.md](../README.md) · [API.md](../API.md) · [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 功能总览

- 在你已经装好的 NTQ 上原地升级，不用重装
- 自动跑新版本的数据库迁移脚本，老数据不会丢
- 升级器自己会被拷贝到 userspace 里再执行，避免"边跑边换自己"的漂移问题

## 配置说明

无用户可配项。升级流程由 CLI 或 UI 触发，参数走默认。

## 常见使用方式

### 场景 1：产品面触发

1. Header / 设置「检查更新」→ confirm（会中断运行中任务）
2. 编排在 userspace updater 子进程跑；切换期短黑窗后进 `/update` 进度页
3. 完成后回到原 session，并有完成提示

### 场景 2：CLI 触发

1. 项目根跑 `python cli.py u`（或 `python userspace/system/updater/upgrade_entry.py`）
2. 官网探测 → 下载 → handoff → 镜像 / 依赖 / DB / 语意 plan → 收尾
3. 开发可用 `NTQ_UPDATE_LOCAL_ZIP` / `NTQ_UPDATE_FORCE_PROBE_JSON` / `NTQ_UPDATE_SKIP_REEXEC=1`

## 常见坑与注意事项

- **升级中途失败：** marker + 阶段幂等可续跑（`NTQ_UPDATE_CONTINUE=1`）；handoff 失败可回滚 updater 备份。勿手动清空 `staging/` 后再 resume。
- **不要在升级过程中开业务 UI：** 进度面 ≠ 业务面；等 plan 成功后再干活。
- **跨版本变更：** 发版把 YAML 放进 `core/infra/updater/upgrade_plans/`；设计见 [notes/auto_upgrade_design.md](./notes/auto_upgrade_design.md)。

## 相关文档

- [概览 README](../README.md)
- [公开 API](../API.md)
- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
- [自动升级设计说明](./notes/auto_upgrade_design.md)
- [术语表](../glossary.yaml)
- [快速上手](../QUICKSTART.md)
