# Strategy how-to 短目录（给助手选文）

每条一行：`id` — 何时读 → `path`（`root=module_doc` `module=strategy`，除非注明 userspace）。

| id | 何时用 | path |
| --- | --- | --- |
| `hooks` | 写/改 `strategy.py`：钩子一览、`ctx`/`records`/`Series` 参数、反模式 | `docs/use_strategy_hooks.md` |
| `indicators` | 指标声明、字段名 `rsi14`/`ma20`/alias、禁止手算 | `docs/use_indicators.md` |
| `write` | 从模板新建、目录与启用步骤 | `docs/write_strategy.md` |
| `settings` | settings 怎么用：`market_id`/`core`/`goal.ratio`/采样/写盘纪律 | `docs/config_strategy_settings.md` |
| `run` | validate 后开跑、`ignore_cache`、job 分层、缓存 | `docs/run_backtest.md` |
| `report` | 读报告、0 机会诊断、改哪一层 | `docs/read_backtest_report.md` |
| `workbench` | Web 制定策略界面怎么走 | `docs/use_strategy_workbench.md` |
| `decision` | 决策者回放（非默认 sim） | `docs/use_decision_maker_mode.md` |
| `sharpe` | 资金层夏普口径 | `docs/how_sharpe_is_calculated.md` |
| `tpl_settings` | 合法 settings 整树对照 | userspace `system/templates/strategies/empty_strategy/settings.py` |
| `tpl_strategy` | `StrategyHooks` 空骨架 | userspace `system/templates/strategies/empty_strategy/strategy.py` |
| `ex_settings` | 可跑通对照（均线） | userspace `strategies/ma_cross_5_20/settings.py` |

**规则：** 写盘契约以 `hooks` 为准（系统常固定注入）；失败换文时只从本表未读过的 `id` 选一条；禁止把整本 `USER_GUIDE.md` 当第一依据（会被截断）。
