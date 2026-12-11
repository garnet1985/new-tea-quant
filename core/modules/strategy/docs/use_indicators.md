# 用技术指标

**对象：** 在 `settings.data.base.indicators` 里声明要用的指标；声明之后，指标值就像 K 线自带的字段一样直接读。钩子怎么写见 [use_strategy_hooks.md](./use_strategy_hooks.md)。

## 为什么要声明

框架统一负责指标计算（口径一致、性能好、可复用）。你在 settings 里说「我要 rsi14 和两条均线」，框架就算好放进数据里；你在钩子里直接读结果。**在钩子里手写循环算 RSI/EMA 是被禁止的**——口径容易和框架不一致，而且慢。

## 声明写法

```python
"data": {
    "base": {
        "data_key": "stock.kline.daily",
        "indicators": {
            "rsi": [{"length": 14}],                          # 生成字段 rsi14
            "sma": [
                {"length": 5, "alias": "ma5"},
                {"length": 20, "alias": "ma20"},
            ],
            "macd": [{"fast": 12, "slow": 26, "signal": 9, "alias": "macd"}],
        },
    },
    "min_required_records": 60,
}
```

## 字段叫什么名字

| 规则 | 例子 |
| --- | --- |
| 单列指标默认 `{指标名}{参数}` | `rsi` + 14 → `rsi14` |
| 想自己定名字就用 `alias` | `alias: "ma20"` → 字段就叫 `ma20` |
| 多列指标（如 MACD 有三列） | 用 `alias` 作前缀；具体列名用工具 `list_indicators` 查 |

## 钩子里怎么读

```python
rsi = records.field("rsi14")
# 或者
today = records.latest
rsi = None if today is None else today.get("rsi14")
```

不确定字段名时：用工具 `list_indicators` 查，或对照可跑示例 `ma_cross_5_20/settings.py`。字段名写错的典型症状是「机会数永远为 0」——钩子读到的全是 `None`。
