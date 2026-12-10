# 如何跑回测

**对象：** 开跑 / 重跑 / 缓存。Agent 用 `start_strategy_job`；CLI 等价见下。

## Agent

1. `strategy_ops`（`action=validate`）通过后立刻 `start_strategy_job`
2. 常用 `job`：`enumerate`（机会）→ `price_factor`（价格）→ `portfolio`（资金）；一次三层也可用产品约定的组合 job
3. **改代码/settings/修错后必须** `ignore_cache: true`
4. 跑完 `read_report`（`kind=execution`，需要的 `layers`）

硬门槛未过（`is_enabled` / `meta.key` / `data.base.data_key` / `simulation.execution.mode`）→ 先见 [config_strategy_settings.md](./config_strategy_settings.md)，不要空转 start。

## CLI（对照）

| 命令 | 说明 |
| --- | --- |
| `python cli.py sim --strategy KEY` | 机会 → 价格 → 资金 |
| `python cli.py se / sp / so --strategy KEY` | 分步 |
| `-f` | 忽略缓存，同 version 重写 |

产物：`userspace/strategies/<策略>/results/simulations/<version>/{enum,price,portfolio}/`  
读数见 [read_backtest_report.md](./read_backtest_report.md)。
