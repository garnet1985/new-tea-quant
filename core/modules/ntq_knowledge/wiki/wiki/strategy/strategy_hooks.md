---
title: 策略钩子怎么写
aliases:
  - 钩子
  - hooks
  - is_opportunity
  - strategy hooks
  - 买卖信号
  - 不触发
  - 交易信号
  - 触发
summary: 钩子怎么写：is_opportunity 契约、ctx/records/Series 用法、最小骨架、指标声明与字段名、常见错误对照。
canonical_docs:
  - strategy:docs/USER_GUIDE.md
---

# 策略钩子怎么写

**对象：** `strategy.py` 里继承 `StrategyHooks` 的策略类。本篇讲钩子怎么写；settings 字段见 [策略 settings 怎么配](./config_strategy_settings.md)。

## 先搞清楚两个词

- **钩子（hook）**：你写的一个判断函数，框架在每个「股票 × 交易日」上调用它，你返回 True/False 表示「这只股今天是不是买入机会」。
- **机会（opportunity）**：钩子返回 True 的那一次判定。回测就是把所有机会串起来算盈亏。

## 必须记住（最常见的四个错）

1. 类写法：`class Xxx(StrategyHooks):`，主入口**必须叫 `is_opportunity`**，签名是 `(self, ctx, records)`，**只返回 True/False**（不是 `has_opportunity`；不是只收 `ctx`；不要 `return Opportunity(...)`）。
2. **当天的 K 线和指标值在 `records` 里，不在 `ctx` 里。** 读自己配的参数用 `ctx.core`；禁止 `ctx.settings`、禁止 `ctx.record_of_today`。
3. 指标必须先在 settings 的 `data.base.indicators` 里声明，声明后像普通字段一样读；**禁止**在钩子里手写循环算 RSI/EMA。
4. **`Records` 没有长度：禁止 `len(records)`**（会直接报错）。「数据够不够 N 条」的判断交给 settings 里的 `min_required_records`，钩子里只需判断字段值是不是 `None`。

## 参数：`ctx` / `records` 各是什么

### `ctx`（StrategyContext）—— 这一轮回测的共享信息

| 用法 | 说明 |
| --- | --- |
| `ctx.core` | settings 里 `core` 块的拷贝；读你自己的阈值、窗口参数 |
| `ctx.capture(name, value)` | 命中机会时记一条备注（如当时的 close 值）；会出现在归因报告里，方便事后分析为什么触发 |
| `ctx.state` | 跨交易日可变的临时状态（谨慎用；首轮验证通常不需要） |
| `ctx.sample_list` | 本轮回测最终采用的股票清单（只读） |
| `ctx.effective_settings` | 框架解析合并后的完整 settings 对象（高级用法，一般不用） |

### `records`（Records）—— 一只股票到今天为止的历史数据

| 用法 | 说明 |
| --- | --- |
| `records.latest` | 最新一根 K 线（字典），没有数据时是 `None` |
| `records.field("rsi14")` | 最新一行的某个数值字段 |
| `records.last(20)` | 最近 20 根 K 线 |
| `records.series()` | 转成 `Series` 对象（做均线交叉等序列计算用这个） |
| `records.has("stock.kline.weekly")` | 某个数据键有没有数据 |

### `Series`（序列计算，易错点集中在这里）

```python
s = records.series()
s.at("close")                    # 最新收盘价；第一个参数是字段名
s.at("ma20", -2)                 # 倒数第二根的 ma20
s.mean_of("amount", 20)          # 最近 20 根的成交额均值
s.crossed_above("close", "ma20") # 收盘价上穿 ma20？
s.crossed_below("ma5", "ma20")   # ma5 下穿 ma20？
```

| 不要这样写 | 要这样写 | 原因 |
| --- | --- | --- |
| `len(records)` | `min_required_records` + 判断字段是否 `None` | Records 没有长度 |
| `s.at(-1)` / `s.mean_of(-20)` | `s.at("close")` / `s.mean_of("close", 20)` | 第一个参数是字段名，不是下标 |
| `list(records)` 拿来做统计 | `s = records.series()` | 统计方法在 Series 上 |
| `ctx.core` 里塞整份 settings | 只放私有阈值 | core 是给钩子的小参数包 |

## 最小可跑骨架

```python
from core.modules.strategy.contracts import Records, StrategyContext, StrategyHooks

class TechMa20Amount(StrategyHooks):
    def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool:
        s = records.series()
        close = s.at("close")
        ma20 = s.at("ma20")  # 前提：settings 里声明了 alias=ma20 的均线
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

## 钩子一览（什么时候被调用、怎么写）

首轮验证通常**只实现** `is_opportunity`，其余都有默认行为。

| 钩子 | 何时调用 | 签名要点 |
| --- | --- | --- |
| **`is_opportunity`** | 每只股票每个交易日（必实现） | `(ctx, records) -> bool` |
| `to_sample_list` | 回测开始前调用一次 | `(ctx, stock_list) -> sequence`；默认原样返回；在这里做自定义的股票过滤 |
| `on_calendar_slice` | 仅 `slice_based` 模式 | `(ctx, calendar_slice) -> list[id]`；决定「今天让哪些股票进信号判定」 |
| `is_new_opportunity` | 仅价格层 | `(ctx, *, previous, gap) -> bool`；同一只股信号连续出现时，算同一笔机会的延续还是开新的一笔（默认按间隔天数判断） |
| `select_portfolio_entries` | 资金层选仓 | `(ctx, opportunities) -> Sequence[Opportunity]`；返回机会对象本身，不是 id |
| `is_stop_loss` / `is_take_profit` | settings 的 goal 段声明了 `custom` 时 | `(ctx, records, *, custom, stage) -> bool`；没声明 custom 就不要实现 |

导入：

```python
from core.modules.strategy.contracts import (
    Records, StrategyContext, StrategyHooks,
)
```

## 指标声明与字段名（钩子会读什么字段）

在 settings 的 `data.base.indicators` 里声明；声明之后指标值像 K 线自带字段一样直接读。**在钩子里手写循环算 RSI/EMA 是被禁止的**（口径易与框架不一致且慢）。

| 规则 | 例子 |
| --- | --- |
| 单列指标默认 `{指标名}{参数}` | `rsi` + 14 → `rsi14` |
| 想自己定名字就用 `alias` | `alias: "ma20"` → 字段就叫 `ma20` |
| 多列指标（如 MACD 三列） | 用 `alias` 作前缀；具体列名用工具 `list_indicators` 查 |

```python
rsi = records.field("rsi14")
# 或者
today = records.latest
rsi = None if today is None else today.get("rsi14")
```

不确定字段名时：用工具 `list_indicators` 查，或对照可跑示例 `ma_cross_5_20/settings.py`。字段名写错的典型症状是「机会数永远为 0」——钩子读到的全是 `None`。

## 写钩子前对照 settings 的清单

1. `indicators` 已声明钩子会读的每个字段（`ma20` / `rsi14` / alias）
2. `core` 里有钩子 `ctx.core.get(...)` 用到的每个键
3. `market_id` 合法（`china_a_stock`，不是 `CN`）
4. `goal.*.stages[].ratio` 已设；`exit_ratio` 只表示卖出比例

改完：`strategy_ops` write → validate → `start_strategy_job`（`ignore_cache: true`）→ **`read_report`**。
