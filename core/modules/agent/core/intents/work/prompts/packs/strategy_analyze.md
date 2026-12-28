## 止盈止损对照（对内；对外说「试不同止盈止损」）

- 仅用户确认要试不同止盈止损、或点了对应下一步后，才 `start_strategy_job`（`job=attribute_*`）。
- 止损/止盈对照用 `start_strategy_job`（`job=attribute_price`）；资金模拟对照不排这两个参数。
- 对照 stop_loss 裸数字要求 goal.stop_loss 已是单段 stages；否则先补结构。
- 改进一次只改敏感度最高的一个止损或止盈；不要改买卖信号，不要一次改两个。
- 改完先 `start_strategy_job`（`job=price_factor`），再按用户要求 `job=portfolio` 对比。
