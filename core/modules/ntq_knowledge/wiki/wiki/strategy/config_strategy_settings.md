---
title: 策略 settings 怎么配
aliases:
  - settings
  - 止盈止损
  - goal
  - stages
  - 配置
  - fees
  - 手续费
  - 费率
  - stock_list_filter
  - sampling
  - to_sample_list
summary: 策略 settings 怎么配：硬门槛、市场、指标、止盈止损、抽样和成交假设。
---

# 策略 settings 怎么配

**对象：** `userspace/strategies/<目录>/settings.py`（文件里是一个 `settings = { ... }` 字典）。
写盘前以这一页为准。对照模板 `empty_strategy/settings.py`。钩子怎么读见 [策略钩子怎么写](./strategy_hooks.md)。成交假设见 [成交假设](./execution_assumptions.md)。

## 顶层块各管什么

```python
settings = {
    "is_enabled": True,            # 总开关：False 时策略不会被系统发现
    "meta": {...},                 # 策略身份：必填 key（与目录名一致）/ display_name
    "market_id": "china_a_stock",  # 在哪个市场交易；可选，见下文（禁止写 CN / SSE）
    "core": {...},                 # 策略自己的参数（阈值、窗口），只有钩子读它
    "data": {...},                 # 用什么数据、算什么指标、股票范围和采样
    "goal": {...},                 # 止盈止损规则和有效期
    "simulation": {...},           # 回测的执行方式和起止日期
    "portfolio": {...},            # 资金怎么分配（价格层之后才用）
    "scanner": {...},              # 扫描模式的可选配置
}
```

手续费、佣金、印花税**不写在 settings 里**：由 `market_rules` 模块按 `market_id` 自动给出，写盘时不要自己发明费率字段。

## 硬门槛（validate / find / start 用同一套标准检查）

| 字段 | 要求 |
| --- | --- |
| `is_enabled` | 必须是 `True` 才会被发现 |
| `meta.key` | 与策略**目录名**完全一致 |
| `meta.display_name` | 非空 |
| `data.base.data_key` | 常用 `stock.kline.daily` |
| `data.min_required_records` | 正整数（最少历史条数；写在 `data` 或 `data.base` 均可） |
| `simulation.execution.mode` | 只能是 `entity_based` 或 `slice_based`（见下文） |

**写错的键会被静默忽略**（不报错、不生效）——这是最常见的坑。改配置时对照模板的嵌套结构，不要自己发明顶层块名。

`data.base.data_key` 写的是「用哪一份已经在库里的数据」。库是空的时，这里不会自己去网上抓，先把对应数据更新下来。日 K 这类按股票分的数据要带上股票；交易日历、货币供应这种全市场共用的，不要再传股票代码。

钩子里看到的 `open` / `close` 是前复权价。要当时的原始价看行里的 `raw`，要后复权看 `hfq`。

自己加的数据契约改完后，当前进程还记着旧的。重新打开一次，或让契约重新扫描，新的才会生效。

## 两种执行模式（`simulation.execution.mode`）

- **`entity_based`（默认推荐）**：每只股票独立走完整流程——信号出现就记一笔机会，一笔一笔算盈亏。适合绝大多数策略。
- **`slice_based`**：按时间切片推进——每个交易日先决定「今天看哪些股票」，再看当天信号。需要按日历控制入场时点时才用（配合钩子 `on_calendar_slice`）。拿不准就用 `entity_based`。

## `market_id`（易错）

合法 id 可用 `list_markets` 查询：`china_a_stock`、`us_stock`、`hong_kong`、`japan_stock`…

| 不要写 | 要写 |
| --- | --- |
| `CN` / `SSE` / `SZSE` / `A` | `china_a_stock` |
| 拿日历键当 market_id | 日历由规则包里的 `calendar_market_id` 解析，是另一个东西 |

不写 `market_id` 时用系统 `data.json` 的 `default_market_id`（一般是 `china_a_stock`）。
注意：market_id 写错时 **validate 可能照样通过**，要到开跑才报 `Unknown market_id` 并降级涨跌停处理——所以必须在写盘时就写对。

## `core`（策略私有参数）

自由字典，**只有钩子读它**。钩子里这样取值：

```python
thr = float(ctx.core.get("ma_length", 20))
```

禁止在钩子里读 `ctx.settings`。要改信号阈值：改 `core` 里的值 + 同步改 `strategy.py` 里的逻辑，两处要一致；指标字段名必须与声明一致（见 [策略钩子怎么写](./strategy_hooks.md)）。

## `data`（数据、指标、股票范围）

```python
"data": {
    "base": {
        "data_key": "stock.kline.daily",
        "indicators": {
            "ma": [{"length": 20, "alias": "ma20"}],
        },
    },
    "stock_list_filter": {
        "include": {"industry": ["半导体", "电子"]},
    },
    "min_required_records": 60,
}
"sampling": {
    "use_sampling": True,
    "strategy": "random",
    "sampling_amount": 300,
    "random": {"seed": 20261210},
}
```

- **抽样不写在 `data` 里。** 要抽样时，顶层 `sampling` 设 `use_sampling: True`，`strategy` 用 `random`、`uniform`、`stratified`、`pool` 等，数量是 `sampling_amount`。不写或 `use_sampling` 为假，就是全量。随机和分层可以把种子写在对应的小字典里，同一份种子每次抽到的股票一样。指定几只股票用 `strategy: "pool"`，名单放在 `pool.stock_ids`。
- **指标怎么用**：在 `indicators` 里按指标名声明，算好后像 K 线字段一样读。字段名、MACD 三列和空值见 [策略里怎么用指标](./indicators.md)。
- **股票范围流水线**：`stock_list_filter`（先按行业等条件筛）→ `sampling`（再抽样）→ 可选钩子 `to_sample_list`（最后自定义过滤）。筛选可以写地区、行业、板块、交易所、上市状态。同一类里写了几个值，满足其中一个就留下；几类一起写，要同时满足。可选的值用 `python cli.py ls stock.industry` 这类命令看，也可以 `python cli.py ls stock` 一次看全。上市状态不是风险警示。抽样还可以用 `blacklist` 排除一批股票。
- **还要别的数据**：财报、宏观、标签写在 `data.required`。标签要写场景短名，例如 `{"data_key": "tag", "params": {"tag_scenario": "market_cap_tier"}}`。钩子里用 `records.series("tag")` 读。标签要先跑过，见 [标签](../tag.md)。
- **改短名等于换策略**：`meta.key` 改了，以前的回测版本不会自动跟过来。

## `goal`（止盈止损）

**核心字段是 `ratio`**——相对成本价的盈亏门槛（止损用负数，`-0.1` = 亏 10% 就触发）：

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
| `ratio` | 触发线：相对成本价涨/跌到多少（必填） |
| `exit_ratio` | 卖掉开仓时那一笔的多少（0 到 1）。0.5 是当初那一笔的一半，不是现在还剩的一半 |
| `close_invest` | 整笔退出，和 `exit_ratio` 为 1 一样 |

两个常见错误：只写 `exit_ratio` 不写 `ratio`（不知道何时触发）；自造 `trigger` / `action` 这类不存在的顶层键。分档、保护止损和到期见 [止盈、止损和到期](../goal_management.md)。

## `simulation` / `portfolio`

```python
"simulation": {
    "execution": {
        "mode": "entity_based",   # 或 slice_based
        "start_date": "",         # 留空 = 数据从哪天有就从哪天跑
        "end_date": "",
    },
}
"portfolio": {
    "initial_capital": 1_000_000,       # 模拟本金
    "allocation": {
        "mode": "equal_capital",        # 每笔机会平均分配资金
        "max_portfolio_size": 10,       # 最多同时持有 10 笔
        "max_weight_per_stock": 0.3,    # 单只股票最多占 30% 仓位
    },
}
```

首次验证一个策略时，先跑 `enumerate`（机会盘点）和 `price_factor`（单笔价格），确认信号本身靠谱，**不要**一上来就跑 `portfolio`（资金层）。

## 助手写盘纪律（操作契约）

1. 目录已存在 → **只** `write` / `patch`，禁止反复 `create`。
2. `strategy.py` 与 `settings.core` / `indicators` 必须同一次改齐，不能只改一半。
3. 小改 settings 优先用 `strategy_ops action=patch`，不要整份重写。
4. `validate` 通过后立刻 `start_strategy_job`（修错后重跑必须带 `ignore_cache: true`，否则读到旧结果）。
5. 跑完必须 `read_report`（`kind=execution`，`layers: ["enum","price"]`），禁止开跑后不读报告就结束。
