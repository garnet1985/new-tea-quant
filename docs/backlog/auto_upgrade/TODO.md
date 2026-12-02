# 自动升级 — 实施 TODO

**设计说明（初衷 / 选型）：** [`core/infra/updater/docs/notes/auto_upgrade_design.md`](../../../core/infra/updater/docs/notes/auto_upgrade_design.md)  
**正式决策摘要：** [`core/infra/updater/docs/DECISIONS.md`](../../../core/infra/updater/docs/DECISIONS.md)（DEC-03 起）  
**约定：** 做完删行；有架构含义时补模块 DEC。UX / AI 不挡 P0–P1。

---

## P0 — 官网分发 + updater handoff（主线先打通）

- [ ] 约定官网「当前/最新版本 + zip URL（+ 可选校验和）」响应形状；实现放 updater 薄客户端 / contracts，**禁止** `infra` import `ntq_external` 实现
- [ ] orchestrator 下载主路径改为官网；保留本地 zip / 环境变量作开发测试
- [ ] `system.json`（或等价）增加 `min_upgrade_from`；低于窗口则拒绝自动升级并提示
- [ ] pipeline：staging 后用新包刷新 `userspace/system/updater` → **re-exec** → 再停服与 `managed_scope` 镜像
- [ ] CLI `u` / `upgrade_entry` 走通上述路径；失败可重入（幂等与日志落盘）
- [ ] 补/改 orchestrator 单测（下载 URL、handoff、min 版本拒绝）

## P1 — 语意 plan + 双车道（跨级核心）

- [ ] 定义 upgrade plan 文件格式与放置路径（每版 `id` + `fast[]` + `slow[]`）
- [ ] loader：按本地旧版本过滤 `(old, new]` ∩ `>= min_upgrade_from`，排序
- [ ] 幂等日志（`userspace/.ntq/update/`）：已执行 plan/op id 跳过
- [ ] **Fast：** 按版本排队执行；首批 op：`settings_key_*`、`run_python`（逃生舱）；未知 op 失败即停
- [ ] **Slow：** 收集 `renew_*` 意图，按 coalesce_key 去重；schema 终态后每 key 一次 renew / dirty 重建
- [ ] 对接官方 handler / data 更新入口；`non_coalesce` 慢步骤仍排队
- [ ] 发版文档：如何新增一条 plan、大版本如何剪枝
- [ ] DEC / USER_GUIDE / orchestrator README 与实现对齐

## P2 — 产品面（后置）

- [ ] BFF：非阻塞探测最新版本；触发升级（编排仍在 userspace updater）
- [ ] FED：有更新提示 → 用户确认 → 进度 / 停服说明 → 重启后状态
- [ ] （可选）升级后 session / 工作台恢复
- [ ] （可选）Agent 对用户 `strategy.py` 出 diff + 人确认；不阻塞框架升级成功
- [ ] （可选）构建期对纯键操作 fold（语义 = 顺序折叠）

## 明确不做（勿开任务）

- 运行时旧 API / 旧 settings 双读兼容层
- 跳级时对 Fast 脚本做 smart-merge
- 以 AI 作为升级正确性的唯一保证
- Drupal 式无限 DB `update_N` 主路径（官方表以 dirty + renew 为准）
