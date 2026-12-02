# 测试用例 — `infra.updater` orchestrator

**模块：** `infra.updater` · **版本：** `0.1.2`

**最低支持核心版本：** `>=0.5.0`

**本文件位置：** `core/infra/updater/core/orchestrator/__test__/`

## Scope

升级编排、下载 URL、清理与迁移子进程调用。

## 边界

**负责：** `core/orchestrator/*`  
**不负责：** 门面注册表（见模块根 `__test__/`）

| Case 文件 | 说明 |
|-----------|------|
| `test_updater_migration_spawn.py` | 缺快照 / 环境变量放行 |
| `test_upgrade_cleanup.py` | 升级清理 helper |
| `test_updater_download_urls.py` | 下载 URL 构造（git 回退） |
| `test_site_release.py` | 官网探测契约 / min_upgrade_from |
| `test_handoff.py` | marker 续跑、updater 备份覆盖回滚 |
| `test_upgrade_plan.py` | 语意 plan 过滤 / coalesce / settings 改写 |
| `test_sandbox_upgrade_smoke.py` | 隔离假包 0.6.1→0.6.2 与跳级 0.6.0→0.6.2（记号 + Fast 键） |
