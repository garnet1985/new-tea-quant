# Upgrade plans（语意化升级脚本）

发版时若有破坏性 userspace / 数据变更，在此目录新增 YAML（或 JSON）。

升级器在 **镜像 + DB 迁移之后** 按版本窗口执行：

1. **Fast**：按 plan 版本排队（settings 键操作、`run_python`）
2. **Slow**：`renew_*` 按 `coalesce_key` 合并后各跑一次（`non_coalesce: true` 除外）

## 文件名

建议：`<to_version>__<short_id>.yaml`，例如 `0.6.1__settings_cleanup.yaml`。

以下划线 `_` 开头的文件会被忽略。

## 最小字段

```yaml
id: "0.6.1__settings_cleanup"   # 幂等键；勿改已发布 id
to_version: "0.6.1"             # 升到该版本时纳入窗口
# from_version: "0.5.0"         # 可选；本地旧版本须 >= 此值

fast:
  - op: settings_key_delete
    path: "fees"
  - op: settings_key_rename
    from: "simulation.old"
    to: "simulation.new"
  - op: settings_key_move
    from: "a.b"
    to: "c.d"
  # - op: run_python
  #   callable: "core.infra.updater.upgrade_plans.scripts.example:run"

slow:
  - op: renew_data_key
    data_key: "stock_klines"    # 官方源；userspace handler 会拒绝
  # - op: renew_table
  #   update_key: "stock_stock_klines"
  # - op: renew_data_key
  #   data_key: "…"
  #   non_coalesce: true        # 不可合并的库内变换
```

## 纪律

- Slow 默认可 coalesce：**仅**幂等终态重算（整表/整源 force renew）
- 库内搬迁/转换必须 `non_coalesce: true`
- 大版本抬高 `min_upgrade_from` 后，删掉窗口外旧 plan 文件
- 未知 `op` → 升级失败（不静默跳过）

详见 `docs/notes/auto_upgrade_design.md` 与 backlog `auto_upgrade/TODO.md`。
