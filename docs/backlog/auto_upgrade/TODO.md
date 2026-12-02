# 自动升级 — 实施 TODO

**设计说明（初衷 / 选型）：** [`core/infra/updater/docs/notes/auto_upgrade_design.md`](../../../core/infra/updater/docs/notes/auto_upgrade_design.md)  
**正式决策摘要：** [`core/infra/updater/docs/DECISIONS.md`](../../../core/infra/updater/docs/DECISIONS.md)（DEC-03 起）  
**约定：** 做完删行；有架构含义时补模块 DEC。UX 不挡 P0–P1。

**能力边界：** P0 = 官网骨架 + handoff，**同契约内**可自动升；P1 = 跨破坏性版本（plan / 双车道）。P0 做完 ≠ 任意跨版本已可用。

**官网侧：** Drupal `ntq_release` 已提供 `GET /api/v1/ntq-release/latest`（本机 `http://127.0.0.1:2026`）。本地 NTQ 把 `membership.json` 的 `base_url` 或 `NTQ_SITE_BASE_URL` 指过去即可。

---

## P0 — 官网分发 + updater handoff（主线先打通）

- [x] 约定官网探测响应：`version` + `zip` URL + **`min_upgrade_from`** + 可选校验和；实现放 orchestrator `site_release.py`（不 import `ntq_external`）
- [x] orchestrator 下载主路径改为官网；**下载前**用响应中的 `min_upgrade_from` 拒绝；包内 `system.json` 二次校验；`NTQ_UPDATE_LOCAL_ZIP` / `NTQ_UPDATE_ALLOW_GIT_FALLBACK` 保留
- [x] `system.json` 增加 `min_upgrade_from`
- [x] pipeline 顺序：下载/解压/plan → 旧进程停服 → 备份+覆盖 updater → re-exec（`NTQ_UPDATE_SKIP_REEXEC` 可同进程测）→ 镜像与收尾
- [x] handoff **marker**（`userspace/.ntq/update/cache/upgrade_marker.json`）阶段续跑
- [x] handoff **备份/回滚**（`updater-backup/`）；覆盖或 re-exec 失败可恢复
- [x] CLI `u` / `upgrade_entry`：探测失败处理、续跑入口（`NTQ_UPDATE_CONTINUE`）
- [x] 单测：`test_site_release.py` / `test_handoff.py`

## P1 — 语意 plan + 双车道（跨级核心）

- [x] 定义 upgrade plan 格式与路径：`core/infra/updater/upgrade_plans/*.yaml`（见该目录 README）
- [x] loader：`(old, new]` + 可选 `from_version`；按 `to_version` 排序
- [x] 幂等日志：`userspace/.ntq/update/cache/upgrade_plan_log.json`
- [x] **Fast：** `settings_key_*` / `run_python`；未知 op 失败即停
- [x] **Slow：** `renew_data_key` / `renew_table`；coalesce；`non_coalesce`；拒绝 userspace handler
- [x] 对接 `DataSourceManager.renew(force=True)`
- [x] 测试：过滤 / coalesce 跳级≡逐级 / settings 改写（`test_upgrade_plan.py`）
- [x] 发版文档：`upgrade_plans/README.md`
- [x] orchestrator README / backlog / DEC 头对齐（实现挂在 migrate 之后）

## P2 — 产品面（后置）

**UX 契约：** 见 design note [§10](../../../core/infra/updater/docs/notes/auto_upgrade_design.md)。摘要：Header/设置入口 → confirm（须说明会中断任务）→ 记 session → 升；**新 BFF+core ready 后**出分步进度页（盖依赖/plan 等长步骤）→ 完成后回 session + 完成提示。进度面 ≠ 业务面；短黑窗不硬撑旧 SPA。

- [x] BFF：`/api/v1/update/{probe,status,session,start,completion}` → `Updater.ux`（编排仍子进程）
- [x] 流水线：`progress_ui` 阶段 + `NTQ_UPDATE_START_PROGRESS_UI_CMD`；长步骤阶段对 status API 可见
- [x] FED：Header 版本轻提示 + 设置「检查更新」；confirm（中断任务说明）；`/update` 切换期提示
- [x] FED：`/update` 分步进度页（轮询 marker phases）
- [x] Session：userspace `upgrade_session.json`；完成后 `UpdateCompletion` 回位 + toast
- [x] Launcher：`start_upgrade` 默认 `KILL` + `START_PROGRESS_UI`（`launcher.py`，`NTQ_LAUNCHER_SKIP_INSTALL`）；`_ui_entry_path` 升级中打开 `/update`

## 明确不做（勿开任务）

- 运行时旧 API / 旧 settings 双读兼容层
- 跳级时对 Fast 脚本做 smart-merge / **构建期对纯键操作 fold**（Fast 逐步排队更稳；合并只留给 Slow 终态任务）
- 以 AI 作为升级正确性的唯一保证
- **升级路径接入 AI**（含对用户 `strategy.py` 出 diff / 人确认）；确定性 plan + UX 已足够，不引入概率性步骤
- Drupal 式无限 DB `update_N` 主路径（官方表以 dirty + renew 为准）
- 自动 renew 用户 data_key / 自定义表
- 承诺停服钩子跨版本兼容（停服由升级中的旧进程在 handoff 前完成）
