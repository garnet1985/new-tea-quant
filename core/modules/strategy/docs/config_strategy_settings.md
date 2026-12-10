# 策略 settings 怎么用

**对象：** `userspace/strategies/<目录>/settings.py`（`settings = { ... }`）。  
写盘 / validate / 开跑前以本篇为准；整树对照 `empty_strategy/settings.py`；钩子读参见 [use_strategy_hooks.md](./use_strategy_hooks.md)。

## 顶层块

```python
settings = {
    "is_enabled": True,
    "meta": {...},                 # 必填 key / display_name
    "market_id": "china_a_stock",  # 可选；见下（禁止 CN / SSE 当 market_id）
    "core": {...},                 # 策略私有参数 → 钩子里 ctx.core
    "data": {...},                 # 数据 / 指标 / 过滤 / 采样
    "goal": {...},                 # 止盈止损过期
    "simulation": {...},           # 回测区间与执行模式
    "portfolio": {...},            # 资金层（price 之后）
    "scanner": {...},              # 扫描可选
}
```

费率**不在** settings：由 `market_rules` 按 `market_id` 提供。

## 硬门槛（validate / find / start 同一套）

| 字段 | 要求 |
| --- | --- |
| `is_enabled` | `True` 才会被发现 |
| `meta.key` | 与策略**目录名**一致 |
| `meta.display_name` | 非空 |
| `data.base.data_key` | 常用 `stock.kline.daily` |
| `data.min_required_records` | 正整数（可写在 `data` 或 `data.base`） |
| `simulation.execution.mode` | `entity_based` 或 `slice_based` |

写错的键常被**静默忽略**——对照模板嵌套，不要自造顶层块名。

## `market_id`（易错）

合法 id（`list_markets` / MarketRules）：`china_a_stock`、`us_stock`、`hong_kong`、`japan_stock`…  

| 不要写 | 要写 |
| --- | --- |
| `CN` / `SSE` / `SZSE` / `A` | `china_a_stock` |
| 日历键当 market_id | 日历由规则包内 `calendar_market_id` 解析 |

省略 `market_id` → 用系统 `data.json` 的 `default_market_id`（一般是 `china_a_stock`）。  
写错 id 时 **validate 可能仍通过**，开跑会出现 `Unknown market_id` 并降级涨跌停处理——必须在写盘时写对。

## `core`（钩子参数）

自由 dict，**只给钩子用**。钩子读：

```python
thr = float(ctx.core.get("ma_length", 20))
```

禁止 `ctx.settings`。改信号阈值只改 `core` + 同步改 `strategy.py` 逻辑；indicators 字段名要与声明一致（见 [use_indicators.md](./use_indicators.md)）。

## `data`

```python
"data": {
    "base": {
        "data_key": "stock.kline.daily",
        "indicators": [
            {"name": "ma", "length": 20, "alias": "ma20"},  # 推荐 list + alias
        ],
        "min_required_records": 30,
    },
    "stock_list_filter": {
        "include": {"industry": ["半导体", "电子"]},
        # 维度：area / industry / board / market / list_status
    },
    "sampling": {"mode": "random", "size": 300, "seed": 20261210},
    "min_required_records": 60,
}
```

- 指标声明后当 K 线字段读；**禁止**钩子里手算 RSI/EMA。  
- 单列默认字段名 `{name}{length}`（如 `rsi14`）；有 `alias` 用 alias。  
- 流水线：`stock_list_filter` → `sampling` → 可选钩子 `to_sample_list`。  
- POC：`sampling.mode=random` + `size≈300` + 固定 `seed`。

## `goal`（止盈止损）

**门槛字段是 `ratio`**（止损用负数，如 `-0.1` = 亏 10%）：

```python
"goal": {
    "stop_loss": {"stages": [{"ratio": -0.1, "exit_ratio": 1.0}]},
    "take_profit": {"stages": [
        {"ratio": 0.1, "exit_ratio": 0.5},   # 涨 10% 卖一半
        {"ratio": 0.2, "exit_ratio": 1.0},   # 涨 20% 清仓
    ]},
    "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
}
```

| 字段 | 含义 |
| --- | --- |
| `ratio` | 相对成本价的盈亏门槛（必填语义） |
| `exit_ratio` | 触发后卖出**仓位比例** 0~1；**不能代替 ratio** |
| `close_invest` | 旧写法：等价整笔退出；新写法优先 `exit_ratio` |

禁止只写 `exit_ratio`、禁止自造 `trigger` / `action` 顶层键。

## `simulation` / `portfolio`

```python
"simulation": {
    "execution": {
        "mode": "entity_based",   # 或 slice_based
        "start_date": "",         # 空 = 有数据尽跑
        "end_date": "",
    },
}
"portfolio": {
    "initial_capital": 1_000_000,
    "allocation": {
        "mode": "equal_capital",
        "max_portfolio_size": 10,
        "max_weight_per_stock": 0.3,
    },
}
```

本轮 POC 通常先 `enumerate` + `price_factor`，**不要**一上来 `job=portfolio`。

## 助手写盘纪律

1. 目录已存在 → **只** `write` / `patch`，禁止反复 `create`。  
2. `strategy.py` 与 `settings.core` / `indicators` **同轮改齐**。  
3. 小改 settings 优先 `strategy_ops action=patch`。  
4. `validate` 通过后立刻 `start_strategy_job`（修错/重跑须 `ignore_cache: true`）。  
5. 跑完必须 `read_report`（`kind=execution`，`layers: ["enum","price"]`），禁止开跑后空转不读报告。
