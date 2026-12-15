---
title: 如何跑回测
aliases:
  - 跑回测
  - 运行回测
  - run backtest
  - cli b
summary: 开跑/重跑/缓存的规则：先 validate 再 start，改过代码必须 ignore_cache，跑完必读报告。
---

# 如何跑回测

**对象：** 开跑 / 重跑 / 缓存的规则。Agent 用 `start_strategy_job` 工具；CLI 等价命令见下。

## Agent 操作步骤

1. 先 `strategy_ops`（`action=validate`）校验通过，然后立刻 `start_strategy_job`
2. 回测分三层，按需选 `job`：`enumerate`（机会盘点：有没有信号）→ `price_factor`（单笔价格：每笔赚不赚）→ `portfolio`（资金模拟：账户整体表现）；首次验证先跑前两层
3. **改过代码或 settings、修过错之后重跑，必须加 `ignore_cache: true`**——否则框架直接给你上次的缓存结果，你以为跑了新的，其实没有
4. 跑完必须 `read_report`（`kind=execution`，按需带 `layers`），禁止跑完不看报告

硬门槛没过（`is_enabled` / `meta.key` / `data.base.data_key` / `simulation.execution.mode`）时不要反复尝试 start——先去修 settings，见 [策略 settings 怎么配](./config_strategy_settings.md)。

## CLI（人工对照用）

| 命令 | 说明 |
| --- | --- |
| `python cli.py sim --strategy KEY` | 机会 → 价格 → 资金，一次跑完。不含决策模拟 |
| `python cli.py se / sp / so --strategy KEY` | 分步跑（机会盘点 / 价格 / 资金） |
| `-f` | 忽略缓存重算，仍写在同一个版本里，不是新开一个 |
| `python cli.py sdv --strategy KEY:3` | 删掉这个策略的第 3 个版本 |

只改名称、是否启用，不会换版本。改了会改变回测结果的设置，才会新开一个版本。

产物位置：`userspace/strategies/<策略>/results/simulations/<version>/{enum,price,portfolio}/`
怎么读数见 [怎么读回测报告](./read_backtest_report.md)。
