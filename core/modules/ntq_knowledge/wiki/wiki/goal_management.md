---
title: 止盈、止损和到期
aliases:
  - goal
  - 目标管理
  - 止盈止损
  - 止盈
  - 止损
  - 到期平仓
summary: 止盈止损写在策略的 goal 里。ratio 是涨跌到多少触发，exit_ratio 是卖掉开仓时那一笔的多少。
---

# 止盈、止损和到期

写在策略 `settings` 的 `goal` 里。`ratio` 是相对成本价涨跌到多少才触发：止损用负数，`-0.1` 是亏 10%。`exit_ratio` 是卖掉当初那一笔的多少，按开仓时的整笔算，不是按现在还剩的仓算。`0.5` 是卖掉一半，`1` 是清掉。整笔退出也可以写 `close_invest: True`，效果和 `exit_ratio` 为 1 一样。

一条里要写 `ratio` 或 `custom` 里的一个，告诉框架何时触发；再写卖多少。只写卖多少、不写何时触发，对不上。

```python
"goal": {
    "stop_loss": {
        "stages": [{"ratio": -0.1, "close_invest": True}],
    },
    "take_profit": {
        "stages": [
            {"ratio": 0.15, "exit_ratio": 0, "actions": ["set_protect_loss"]},
            {"ratio": 0.3, "exit_ratio": 0.5},
            {"ratio": 0.5, "close_invest": True},
        ],
    },
    "protect_loss": {"ratio": 0, "close_invest": True},
    "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
}
```

涨 15% 那一档 `exit_ratio` 是 0，表示先不卖，只打开保护止损：回到成本价就清仓。`set_protect_loss` 和 `set_dynamic_loss` 才会用到下面的 `protect_loss`、`dynamic_loss`。动态止损的 `ratio` 是从最高点回撤多少。

想用自己的条件，把 `ratio` 换成 `custom`，名字对应钩子 `is_stop_loss` 或 `is_take_profit`。同一条里不要又写 `ratio` 又写 `custom`。

持仓到期写 `expiration`。`fixed_window_in_days` 是多少天后强制平仓。`mode` 可以是开仓日起算（`open_day`）、交易日（`trading_day`）或日历日（`natural_day`）。不写时按开仓日。

各档卖出的比例不必加起来刚好是 1。没卖完的，可以交给后面的档、保护止损、动态止损、到期，或模拟结束时的处理。
