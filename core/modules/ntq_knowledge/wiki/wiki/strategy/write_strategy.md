---
title: 如何编写策略
aliases:
  - 写策略
  - 编写策略
  - create strategy
  - strategy.py
  - 策略文件
summary: 从模板五步新建一条可跑策略：复制模板→改身份→改配置→写钩子→验证。
---

# 如何编写策略

**对象：** 从模板新建一条能跑起来的策略。钩子 API 见 [策略钩子怎么写](./strategy_hooks.md)；指标见 [用技术指标](../wiki/indicators.md)。

## 五步走

1. **复制模板**（不要从零手写整个目录）：
   ```bash
   python cli.py -n my_strategy
   # 或手动复制 userspace/system/templates/strategies/empty_strategy/
   ```
2. **改 `settings.py`**：`is_enabled` 设为 `True`；改 `meta.key`（必须与目录名一致）、`display_name`、`description`。
3. **按需改配置**：`core`（策略参数）、`data.base.indicators`（指标声明）、`sampling` / `stock_list_filter`（股票范围）、`simulation.execution`（执行模式与区间）。
4. **改 `strategy.py`**：类改成自己的名字，实现 `is_opportunity(self, ctx, records) -> bool`（今天的信号判定）。
5. **验证**：UI「制定策略」里刷新列表后跑枚举/回测；或 CLI `python cli.py sim --strategy my_strategy -f`（`-f` 忽略缓存）。

## 硬门槛（缺一个都跑不起来）

- 类必须继承 `StrategyHooks`（禁止裸写 `class Strategy:`）
- `data.base.data_key` + `min_required_records`（用什么数据、至少多少条）
- `simulation.execution.mode` 只能是 `entity_based` 或 `slice_based`
- `create` 之后不要整份重写 settings（会把模板结构弄丢）；小改用 `patch`

## 对照参考

- 模板：`userspace/system/templates/strategies/empty_strategy/`
- 可跑示例：`userspace/strategies/ma_cross_5_20/`
- 字段见 [策略 settings 怎么配](./config_strategy_settings.md)
- 显示名要中英两套时，在 `settings.py` 里用 `loc(zh_hans="...", en="...", default="zh_hans")`。在制定策略页按当前语言保存，可能把这两套压成一句当前语言的文字。要保留双语，就直接改文件。
