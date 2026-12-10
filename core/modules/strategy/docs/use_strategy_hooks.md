# 策略钩子与参数怎么用

**对象：** `strategy.py` 继承 `StrategyHooks`。本篇给写钩子用（短、固定注入）；settings 字段见 [config_strategy_settings.md](./config_strategy_settings.md)；指标字段见 [use_indicators.md](./use_indicators.md)。

## 必须记住

1. `class Xxx(StrategyHooks):`，主入口 **`is_opportunity(self, ctx, records) -> bool`**  
   （不是 `has_opportunity`；不是只收 `ctx`；**只返回 bool**，不要 `return Opportunity(...)`）。
2. **当日 K 线 / 指标在 `records`，不在 `ctx`。** 读参用 **`ctx.core`**；禁止 `ctx.settings` / `ctx.record_of_today`。
3. 指标在 `settings.data.base.indicators` 声明后当字段读；禁止钩子里手算 RSI/EMA。
4. **`Records` 没有 `__len__`：禁止 `len(records)`。** 条数门槛用 `data.min_required_records`。

## 参数：`ctx` / `records`

### `StrategyContext`（`ctx`）

| 用法 | 说明 |
| --- | --- |
| `ctx.core` | `settings.core` 的拷贝；读阈值、窗口等 |
| `ctx.capture(name, value)` | 命中后写入机会归因（报告可见） |
| `ctx.state` | 跨日可变状态（慎用；POC 通常不用） |
| `ctx.sample_list` | 指纹后的最终样本（只读场景） |
| `ctx.effective_settings` | 框架解析后的 settings 对象（高级） |

### `Records`（一只股、当日 as-of）

| 用法 | 说明 |
| --- | --- |
| `records.latest` | base 最后一行 `dict` 或 `None` |
| `records.field("rsi14")` | 最新一行数值字段 |
| `records.last(20)` | 末尾 n 行 |
| `records.series()` / `series("其它 data_key")` | 得到 `Series` |
| `records.has("stock.kline.weekly")` | 该键是否有数据 |

### `Series`（易错）

```python
s = records.series()
s.at("close")                    # 最新 close；第一参是字段名
s.at("ma20", -2)                 # 倒数第二根
s.mean_of("amount", 20)          # 末 20 根均值；禁止 mean_of(-20)
s.crossed_above("close", "ma20")
s.crossed_below("ma5", "ma20")
```

| 不要 | 要 |
| --- | --- |
| `len(records)` | `min_required_records` + 字段是否 `None` |
| `s.at(-1)` / `s.mean_of(-20)` | `s.at("close")` / `s.mean_of("close", 20)` |
| `list(records)` 当序列统计 | `s = records.series()` |
| `ctx.core` 里塞整份 settings | 只放私有阈值 |

## 最小可跑骨架

```python
from core.modules.strategy.contracts import Records, StrategyContext, StrategyHooks

class TechMa20Amount(StrategyHooks):
    def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool:
        s = records.series()
        close = s.at("close")
        ma20 = s.at("ma20")  # 须在 settings.indicators 声明 alias=ma20
        if close is None or ma20 is None or close <= ma20:
            return False
        amount = s.at("amount")
        win = int(ctx.core.get("amount_window", 20))
        avg = s.mean_of("amount", win)
        if amount is None or avg is None or avg <= 0 or amount <= avg:
            return False
        ctx.capture("close", close)
        ctx.capture("ma20", ma20)
        ctx.capture("amount", amount)
        return True
```

## 钩子一览（签名）

POC 入场通常**只实现** `is_opportunity`。

| 钩子 | 何时调用 | 签名要点 |
| --- | --- | --- |
| **`is_opportunity`** | 每标的每日（必实现） | `(ctx, records) -> bool` |
| `to_sample_list` | 回测开始前一次 | `(ctx, stock_list) -> sequence`；默认原样返回；做确定性过滤 |
| `on_calendar_slice` | 仅 `slice_based` | `(ctx, calendar_slice) -> list[id]`；决定当日进 `is_opportunity` 的实体 |
| `is_new_opportunity` | 仅 price_factor | `(ctx, *, previous, gap) -> bool`；是否开新段；默认看 merge gap |
| `select_portfolio_entries` | 资金层选仓 | `(ctx, opportunities) -> Sequence[Opportunity]`；返回机会对象不是 id |
| `is_stop_loss` / `is_take_profit` | goal 段声明了 `custom` | `(ctx, records, *, custom, stage) -> bool`；未声明 custom 勿实现 |

导入：

```python
from core.modules.strategy.contracts import (
    Records, StrategyContext, StrategyHooks,
)
```

## 与 settings 的对齐清单

写钩子前确认 settings：

1. `indicators` 已声明钩子会读的字段（`ma20` / `rsi14` / alias）  
2. `core` 里有钩子 `ctx.core.get(...)` 用到的键  
3. `market_id` 合法（`china_a_stock`，不是 `CN`）  
4. `goal.*.stages[].ratio` 已设；`exit_ratio` 只表示卖出仓位占比  

改完：`strategy_ops` write → validate → `start_strategy_job`（`ignore_cache: true`）→ **`read_report`**。
