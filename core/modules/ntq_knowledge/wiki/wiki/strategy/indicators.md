---
title: 策略里怎么用指标
aliases:
  - 指标
  - RSI
  - MACD
  - 均线
  - ma
summary: 在 settings 里声明指标，钩子里读 K 线上的字段。前面几天是空的。参数用 length，不要用 window。
---

# 策略里怎么用指标

在 `settings` 的 `data.base.indicators` 里声明。回测时会算好，写到每根 K 线上。钩子里直接读字段，不要自己循环算均线或 RSI。

```python
"indicators": {
    "ma": [
        {"length": 5, "alias": "ma5"},
        {"length": 20, "alias": "ma20"},
    ],
    "rsi": [{"length": 14}],
}
```

这是一个字典，键是指标名。同一种指标可以声明好几条。写成列表、或把参数叫成 `window`，加载时会对不上。

## 字段叫什么

- 单列、没写别名：名字加周期，例如 14 日 RSI 是 `rsi14`，20 日均线是 `ma20`。
- 写了 `alias`：就用这个名字。多列指标会变成「别名_那一列」。
- 别名不能和 `close` 这类行情字段重复，也不能两条用同一个名字。

MACD 建议写成：

```python
"macd": [{"fast": 12, "slow": 26, "signal": 9, "alias": "macd"}]
```

这时三列是：

- 快线：`macd_macd_12_26_9`
- 慢线：`macd_macds_12_26_9`
- 柱：`macd_macdh_12_26_9`

不写别名时，柱叫 `macdh_12_26_9`。改了快慢周期，名字里的数字会跟着变。

## 前面几天是空的

20 日均线的前 19 根没有值，这是正常的。钩子里读到 `None` 就跳过，不要当成可以买。字段名写错时，读到的也全是空，机会数会一直是 0。

只给收盘价时，RSI、均线还能算。ATR、能量潮这类还要高低价或成交量。

图表只画声明过的指标。钩子里临时再算一次，图上不会出现。

看本机有哪些指标名：`python cli.py ls indicators`。名字写错时，计算会失败并留下空值，不会另外报一个很显眼的错。写完先对一下名单。

改了指标参数，回测结果却没变时，先看策略设置里是不是还在用旧参数。脚本里临时算的一次，和设置里声明后由回测算的，是两条路，互不影响。

## 照着写一条 MACD 金叉

金叉这里指柱从小于等于 0，变成大于 0。

1. `python cli.py -n macd_golden_cross`。模板里的短名仍是 `empty_strategy`，立刻改成 `macd_golden_cross`。
2. 在同一份 `settings.py` 里改 `data`，不要另外再写一个顶层的 `data`。指标写成上面的 MACD 声明，`min_required_records` 可以先写成 60。止盈止损和资金那几块留着。费率不写在这里。
3. 钩子里取最近两根的柱。任意一根是空，就返回不是机会。上一根小于等于 0、这一根大于 0，才算机会。可以用 `ctx.capture` 记下当时的快线、慢线和柱。
4. `python cli.py sim --strategy macd_golden_cross`，或到「制定策略」里跑。报告在该策略的 `results/simulations/` 下，没有单独的 `reports` 目录。

RSI 低于 30 的写法：声明 `{"rsi": [{"length": 14}]}`，钩子读当天的 `rsi14`，是空就跳过，小于 30 才算机会。
