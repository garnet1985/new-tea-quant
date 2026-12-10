# 编写策略

**对象：** 从模板新建一条可跑策略。钩子 API 见 [use_strategy_hooks.md](./use_strategy_hooks.md)；指标见 [use_indicators.md](./use_indicators.md)。

## 步骤

1. 复制模板（不要手写空树）：
   ```bash
   python cli.py -n my_strategy
   # 或复制 userspace/system/templates/strategies/empty_strategy/
   ```
2. 改 `settings.py`：`is_enabled: True`，改 `meta.key` / `display_name` / `description`（key 与目录名一致）。
3. 按需改 `core`、`data.base.indicators`、`sampling` / `stock_list_filter`、`simulation.execution`。
4. 改 `strategy.py`：重命名类，实现 **`is_opportunity(self, ctx, records) -> bool`**。
5. UI「制定策略」刷新列表 → 跑枚举/回测；或 CLI `python cli.py sim --strategy my_strategy -f`。

## 硬门槛

- 类继承 `StrategyHooks`；禁止裸 `class Strategy:`
- `data.base.data_key` + `min_required_records`
- `simulation.execution.mode` ∈ `{entity_based, slice_based}`
- create 后不要整份重写 settings 丢掉模板；小改用 patch

## 对照

- 模板：`userspace/system/templates/strategies/empty_strategy/`
- 可跑示例：`userspace/strategies/ma_cross_5_20/`
- 字段总览：[USER_GUIDE.md](./USER_GUIDE.md)「配置说明」
