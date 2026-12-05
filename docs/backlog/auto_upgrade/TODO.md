# 自动升级 — 状态

**主线（P0–P2）已完成。** 设计见 [`core/infra/updater/docs/notes/auto_upgrade_design.md`](../../../core/infra/updater/docs/notes/auto_upgrade_design.md)；决策见 [`DECISIONS.md`](../../../core/infra/updater/docs/DECISIONS.md) DEC-03～06。

**自动升级地板：** `min_upgrade_from = 0.6.1`（本地须 ≥ 0.6.1）；从 **0.6.2** 起可用官网探测自动升。更旧安装需人工中间版或重装。

| 阶段 | 能力 |
|------|------|
| **P0** | 官网探测 + zip + handoff（marker / 备份回滚 / re-exec） |
| **P1** | 语意 `upgrade_plans`（Fast 排队 / Slow coalesce） |
| **P2** | `Updater.ux` + BFF/FED 确认、进度页、session 恢复 |

**明确不做：** 运行时兼容垫片；Fast smart-merge / 键 fold；升级路径接 AI；自动 renew 用户 data_key；停服钩子跨版本兼容。

---

## 有意推迟（择机）

- settings「需人工」清单带到 `UpgradeMarker` / status，进度页可见
- `backup/settings/` 与 `upgrade_plan_log.json` 跨版本保留策略
- resume 在用户手动清 `staging/` 后的韧性（现硬失败）
- Slow `renew_*` 改为子进程以收回 orchestrator→`DataSourceManager` 豁免

## 已补（与 loc 共存）

- settings Fast 改写支持 ``loc(...)``：AST 收成 `LocalizedText` 再 mutate，回写保留 `loc()`；其它 Call / Name 引用仍跳过记人工
