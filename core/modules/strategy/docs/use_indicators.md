# 用技术指标

**对象：** 在 `settings.data.base.indicators` 声明指标，钩子只读 K 线字段。写钩子契约见 [use_strategy_hooks.md](./use_strategy_hooks.md)。

## 声明

```python
"data": {
    "base": {
        "data_key": "stock.kline.daily",
        "indicators": {
            "rsi": [{"length": 14}],                          # 字段 rsi14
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

## 命名

| 规则 | 例子 |
| --- | --- |
| 单列默认 `{name}{length}` | `rsi`+14 → `rsi14` |
| `alias` 固定字段名 | `alias: "ma20"` → 读 `ma20` |
| 多列（如 MACD） | 用 `alias` 前缀；列名以框架/list_indicators 为准 |

## 钩子里怎么读

```python
rsi = records.field("rsi14")
# 或
today = records.latest
rsi = None if today is None else today.get("rsi14")
```

**禁止**在钩子里手写 RSI/EMA 循环。不确定字段名时用工具 `list_indicators`，或对照可跑策略 `ma_cross_5_20/settings.py`。
