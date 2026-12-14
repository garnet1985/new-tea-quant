# Strategy — 用户指南

**模块：** `modules.strategy` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

`Strategy 是策略执行核心——发现策略、加载配置、跑扫描和回测，把结果落到磁盘。`  
相关：[README.md](../README.md) · [API.md](../API.md) · [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 功能总览

- 自动发现 `userspace/strategies/` 下的策略，列出可以跑哪些
- 跑"扫描"：用最新行情找今天 / 上一交易日有哪些股票触发买入信号
- 跑"机会盘点"：回看历史某段时间，策略一共触发多少次机会
- 跑"回测"：在机会盘点之上再叠两层——单笔价格盈亏、组合资金曲线，看真实账户能不能赚钱
- 跑完产物自动落盘，带版本号和指纹缓存，配置没变就直接复用上次结果

## 配置说明

策略的用户可配项都在 `userspace/strategies/<你的策略>/settings.py`。下面是最常调的几组字段（全字段说明见 `userspace/strategies/settings_example.py`）：

| 配项 | 在哪配 | 默认值 | 说明 |
|------|--------|--------|------|
| `is_enabled` | settings.py 根级 | `False` | 是否被框架发现；忘了开列表里看不到 |
| `meta.key` | settings.py `meta` | 必填 | CLI `--strategy` 用的短名 |
| `core` | settings.py `core` | `{}` | 策略私有参数（阈值、窗口等），键名自定 |
| `data.base.data_key` | settings.py `data.base` | `stock.kline.daily` | 读哪路 bar（回放/DM 唯一取数身份；演示 1h 用 `stock.kline.1h`，表可空） |
| `data.base.indicators` | settings.py `data.base` | `{}` | 要顺带算的技术指标（rsi / sma / macd 等） |
| `data.min_required_records` | settings.py `data` | `100` | 至少多少根历史 K 线才参与回测 |
| `data.stock_list_filter` | settings.py `data` | 无 | 按地域 / 行业 / 板块 / 交易所 / 上市状态过滤股票池 |
| `sampling` | settings.py `sampling` | 不采样 | 想先在小样本上快跑时开启；`stratified` 分层键来自当前市场 `sampling.strata`（未配置则校验失败） |
| `simulation.execution.start_date` / `end_date` | settings.py `simulation.execution` | 空=用全量数据范围 | 回测区间（YYYYMMDD） |
| `simulation.execution.bar_interval` | settings.py `simulation.execution` | `1d` | 推进轴粒度（形态 `Nm\|Nh\|Nd`，如 `1d`/`1h`/`5m`）；与 `data.base` 解耦，不反推契约 |
| `simulation.execution.mode` | settings.py `simulation.execution` | `entity_based` | 逐股跑还是按日历切片跑 |
| `goal.stop_loss` / `goal.take_profit` / `goal.expiration` | settings.py `goal` | 无 | 止损 / 止盈 / 最长持有天数 |
| `market_id`（费率随之） | settings.py 可选；缺省用 `data.json` `default_market_id` | `china_a_stock` | 费率在 market_rules `costs.fee_components`，不在策略 settings |
| `simulation.assumption.tradability.slippage` | settings.py `simulation.assumption.tradability` | 进出场各 `5.0` bps | 进出场滑点 |
| `portfolio.initial_capital` | settings.py `portfolio` | `1_000_000` | 初始资金（100 万） |
| `portfolio.allocation.max_portfolio_size` | settings.py `portfolio.allocation` | `10` | 同时最多持几只 |
| `portfolio.allocation.max_weight_per_stock` | settings.py `portfolio.allocation` | `0.3` | 单票最大仓位权重 |
| `scanner.use_strict_previous_trading_day` | 扫描入口按本次模式写入 | `True` | 这次是否按严格交易日扫。页面、命令行和助手决定，改存盘值不会换档 |

## 常见使用方式

### 场景 1：列一下当前发现了哪些策略

1. 仓库根目录跑 `python cli.py ls strategies`。
2. 输出里每行是一个策略（短名 + 显示名 + 路径）。
3. UI 路径：跑 `python launcher.py` 打开界面，点顶栏"制定策略"，列表里就是全部已启用的策略。
4. 看不到自己写的策略？先查 `settings.py` 里 `is_enabled` 是不是 `True`，目录是不是放在了 `_` 开头的目录下。

### 场景 2：跑一次扫描（找全市场机会）

1. 先把数据拉到最新：`python cli.py r`。
2. 跑扫描：`python cli.py c --strategy 你的策略key`；不带 `--strategy` 会把所有启用的策略都扫一遍。
3. 终端会列出每只股票命中信号的时间和关键读数。
4. UI 路径：顶栏"策略选股" → 选策略 → 点扫描，结果直接出表格。

### 场景 3：跑一次模拟（单策略回测）

1. 确认 `settings.py` 里 `simulation.execution.start_date` / `end_date` 已设好。
2. 一条命令跑三层：`python cli.py sim --strategy 你的策略key`（内部依次跑机会盘点 → 价格 → 组合）。
3. 想只跑某一层：分别用 `python cli.py se` / `sp` / `so --strategy 你的策略key`。
4. UI 路径：顶栏"制定策略" → 选策略 → 按 Stepper 三步（机会盘点 → 价格回测 → 组合模拟）逐一点运行。

### 场景 4：修改策略的配置（调回测区间、初始资金、分配方式）

1. 打开 `userspace/strategies/<你的策略>/settings.py`。
2. 改回测区间：改 `simulation.execution.start_date` / `end_date`；改初始资金：改 `portfolio.initial_capital`；改持仓数 / 单票权重 / 分配方式：改 `portfolio.allocation`。
3. 保存文件。
4. 重新跑 `python cli.py sim --strategy 你的策略key`——配置变了指纹就变，会自动重算并生成新版本，旧版本产物还在。
5. UI 路径：在"制定策略"详情页左侧设置面板改，保存等价于写回 `settings.py`。

### 场景 5：看回测产物（报告在哪、怎么看）

1. 优先在 UI 看：策略详情页下方就是本次运行的报告面板，能点开单只股票看 K 线和买卖点。
2. 磁盘产物在 `userspace/strategies/<策略路径>/results/simulations/{版本号}/`，分三层：
   - `enum/`：机会盘点出来的机会清单
   - `price/`：每只股两个 CSV（投资明细 + 目标达成）
   - `portfolio/`：组合层报告（`overall_report.json`、`equity_curve.json`、`trades.json`）
3. 同目录的 `meta.json` 是版本索引，列出每个版本对应的配置快照。

## 展示文案与多语言

- 默认把 `meta.display_name` / `description` 等写成**普通字符串**即可（用户策略照旧）。
- 需要中英双语时，在 `settings.py` 里用 **`loc`**（`from core.infra.locale import loc`；与产品 `Locale.t(key)` 不同。标签 / data_contract 等 userspace 配置也用这一处，不要从各业务模块各引一份）：

```python
from core.infra.locale import loc

"display_name": loc(
    zh_hans="我的策略",
    en="My strategy",
    default="zh_hans",
),
```

- 语言码一律小写：`en` / `zh_hans` / `zh_hant`。文案就写在 `loc(...)` 参数里，没有第二份 locale 文件。
- 注意：Workbench 若按当前语言展示串回写 `settings.py`，可能把 `loc(...)` 压成单语明文；完整双语以手改源码为准。

## 常见坑与注意事项

- **改了策略代码，跑回测还是旧结果：** 回测走指纹缓存——只要配置和代码没变化，框架直接复用上次结果。想强制重跑就加 `-f`（例如 `python cli.py sim -f --strategy xxx`）；UI 里对应"忽略缓存"开关。
- **settings 写错字段名没报错也没生效：** 配置是宽容解析，写错的键会被静默忽略。改完对照 `userspace/strategies/settings_example.py` 检查拼写和嵌套层级，特别是 `simulation.execution` 和 `portfolio.allocation` 这种多层结构。
- **扫描被拒绝：** 没有日 K 时演示和严格都不能扫。严格模式只看数据：真实交易日能解析、本地交易日历覆盖这一天、当天有行情的股票数达到上一开市日的八成。对不齐就改 `--demo`，或先把行情和日历更新齐。不写 `--demo` / `--strict` 时，pro 默认严格，其余默认演示。演示扫描不超过设置里的假定截止日；行情没到那一天，就用最后完整的数据日。截止日是空的，就用最后有行情的交易日。细则见 [DEC-36](./DECISIONS.md)。
- **列表里看不到刚写的策略：** 依次检查——`is_enabled: True`、`settings.py` 和 `strategy.py` 都在、目录不在 `_` 开头路径下（`_template/` 不参与发现）、目录名是字母开头的 ASCII。
- **跑出来的机会为 0：** 先看 `data.min_required_records` 是不是设太大（默认 100，新股或短时间窗容易全军覆没）；再把 `core` 里的阈值调松验证链路通不通。

## 相关文档

- [概览 README](../README.md)
- [公开 API](../API.md)
- [架构](./ARCHITECTURE.md)
- [术语表](../glossary.yaml)
- [快速上手](../QUICKSTART.md)

---

## 如何编写策略

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

## 从模板创建

最快的方式是复制空模板：

```bash
python cli.py -n my_rsi_strategy
```

会在 `userspace/strategies/my_rsi_strategy/` 下生成两个文件：`strategy.py` 和 `settings.py`。模板里的 `meta.key` 仍是 `empty_strategy`，**立刻改成与目录名相同**（这里是 `my_rsi_strategy`）。

## 两个文件

策略由两个文件组成：

| 文件            | 职责                                           |
| ------------- | -------------------------------------------- |
| `strategy.py` | 策略钩子，继承 `StrategyHooks`，实现 `is_opportunity` |
| `settings.py` | 策略配置，一个 Python 字典                            |

## strategy.py

继承 `StrategyHooks`，**必须实现** `is_opportunity`：

```python
from core.modules.strategy.contracts import (
    Records,
    StrategyContext,
    StrategyHooks,
)


class RsiStrategy(StrategyHooks):
    def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool:
        today = records.latest
        if today is None:
            return False
        rsi = today.get("rsi14")  # settings.data.base.indicators 声明后写入
        if rsi is None:
            return False
        ctx.capture("rsi", rsi)
        ctx.capture("close", today.get("close"))
        return rsi < 30
```

指标在 `settings.data.base.indicators` 声明，钩子只读 K 线字段。不要手写 RSI/EMA。MACD 金叉见 [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)。

### 钩子与取数（摘要）

| 钩子 | 必须 | 说明 |
| --- | -- | --- |
| `is_opportunity(ctx, records) -> bool` | 是 | 每日每股；只返回 True/False，框架建 Opportunity |
| `on_calendar_slice` / `select_portfolio_entries` / goal custom | 否 | 见专文 |

`ctx`：信息、池、`state`（跨日）、`capture`（本笔归因）。**当日数据在 `records` 等载荷上，不在 `ctx`。**  
常用：`records.latest`、`records.series(key)`、`records.series().crossed_above(...)`。

完整钩子签名、`Series` / `Records` / `CalendarSlice` / `Opportunities` 工具表与示例 → **[策略钩子与载荷工具](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)**（用户与 AI 写 `strategy.py` 时优先读）。

## settings.py

```python
settings = {
    "is_enabled": True,
    "meta": {
        "key": "my_rsi_strategy",
        "display_name": "RSI 超卖策略",
        "description": "RSI(14) 低于 30 时买入",
    },
    "core": {
        "rsi_threshold": 30,
    },
    "data": {
        "base": {
            "data_key": "stock.kline.daily",
            "params": {},
            "indicators": {"rsi": [{"length": 14}]},
        },
        "min_required_records": 30,
        "required": [],
    },
    "goal": {
        "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        "stop_loss": {"stages": [{"ratio": -0.10, "close_invest": True}]},
        "take_profit": {"stages": [{"ratio": 0.30, "close_invest": True}]},
    },
    "simulation": {
        "execution": {"start_date": "", "end_date": "", "mode": "entity_based"},
        "assumption": {"template": "standard"},
    },
    "portfolio": {
        "initial_capital": 1_000_000,
        "allocation": {
            "mode": "equal_capital",
            "max_portfolio_size": 10,
            "max_weight_per_stock": 0.3,
            "lots_per_trade": 1,
        },
    },
    "scanner": {
        "use_strict_previous_trading_day": True,
    },
}
```

### 必填字段

| 字段                               | 说明                             |
| -------------------------------- | ------------------------------ |
| `meta.key`                       | 策略唯一标识，应与目录名一致               |
| `data.base.data_key`             | 主数据契约，通常是 `stock.kline.daily`  |
| `simulation.execution.mode`      | `entity_based` 或 `slice_based` |
| `simulation.assumption.template` | 交易假设模板                         |
| `portfolio.allocation.mode`      | 资金分配模式                         |

详细的 settings 字段参考见 [配置策略 settings](../../ntq_knowledge/wiki/wiki/strategy/config_strategy_settings.md)。

## 执行模式选择

| 模式             | 适用         | 特点                  |
| -------------- | ---------- | ------------------- |
| `entity_based` | 少股票、长时间窗口  | 按股票分组，每组跑完整时间线      |
| `slice_based`  | 多股票、中等时间窗口 | 按日历切片，每片处理全部股票，内存安全 |

## 自定义止盈止损钩子

如果 `goal` 中用了 `custom` 触发条件，需要在 strategy.py 中实现：

```python
def is_stop_loss(self, ctx, records, *, custom, stage) -> bool:
    if custom == "below_ma20":
        # 正路：settings 声明 ma20 后读字段；或用序列工具
        close = records.field("close")
        ma = records.field("ma20")
        return close is not None and ma is not None and close < ma
    return False


def is_take_profit(self, ctx, records, *, custom, stage) -> bool:
    if custom == "rsi_overbought":
        today = records.latest
        rsi = None if today is None else today.get("rsi14")
        return rsi is not None and rsi > 70
    return False
```

settings.py 中对应配置：

```python
"goal": {
    "stop_loss": {"stages": [{"custom": "below_ma20", "close_invest": True}]},
    "take_profit": {"stages": [{"custom": "rsi_overbought", "close_invest": True}]},
}
```

## 完整流程

1. `python cli.py -n my_strategy` — 从模板创建（界面列表不能直接「新建」）
2. 把 `settings.py` 的 `meta.key` 改成 `my_strategy`（与目录名一致）
3. 编写 `strategy.py` 的 `is_opportunity`（指标见 [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)）
4. 配齐 `settings.py`（也可之后在制定策略左侧改参数）
5. 导航 **制定策略** 分步跑，或 `python cli.py sim --strategy my_strategy`
6. 报告在 `{strategy}/results/simulations/{vid}/`，看图诊断

界面操作见 [从界面制定策略](../../ntq_knowledge/wiki/wiki/strategy/strategy_workbench.md)。看图见 [如何读回测报告](../../ntq_knowledge/wiki/wiki/strategy/read_backtest_report.md)。

---

## 策略 settings 配置详解

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

描述 `settings.py` 的完整结构。字段是 Python 字典，大部分时候当 JSON 写即可。

## 顶层结构

```python
settings = {
    "is_enabled": True,  # bool, 策略是否启用
    "meta": {...},  # 策略元信息
    "market_id": "china_a_stock",  # str, 可选；缺省用系统设置 default_market_id
    "core": {...},  # 策略私有参数（自由定义）
    "data": {...},  # 数据声明
    "simulation": {...},  # 回测执行配置
    "goal": {...},  # 止盈止损过期规则
    "sampling": {...},  # 股票池采样
    "portfolio": {...},  # 资金管理
    "scanner": {...},  # 扫描配置
}
```

必须字段：`meta.key`（应与策略目录名一致）。加载时会对缺块补默认，所以省略某些块也能跑；新建策略请用模板写全 `data` / `goal` / `simulation` / `portfolio`，不要只留 `meta`。settings **不和** `data.json` 合并。费率不在策略 settings：见 market_rules `costs.fee_components`。

## meta

```python
"meta": {
    "key": "rsi_v1",               # str, 必填, 策略唯一标识, CLI 用 --strategy 找它
    "display_name": "RSI 超卖反弹",   # str, 显示名
    "description": "RSI 低于 30 时买入",  # str, 描述
    "category": "mean_reversion",  # str, 分类
    "keywords": ["rsi", "oversold"],  # list[str], 关键词
}
```

注意：改 `key` 等于换了一个策略，历史版本不会自动关联。

## core

策略私有参数，自由定义。在钩子里读 **`ctx.core`**（`settings.core` 的拷贝），例如 `int(ctx.core["lookback_days"])`。**不要**写 `ctx.settings`（`StrategyContext` 无此属性）。

```python
"core": {
    "rsi_period": 14,            # int
    "rsi_threshold": 30,         # float
    "rebalance_period": "year",  # str
}
```

无固定字段名，策略自定义。

## data

声明策略需要什么数据。

```python
"data": {
    "base": {
        "data_key": "stock.kline.daily",   # str, 基础 K 线数据
        "params": {},                       # dict；顶层 OHLC 已是前复权
        "indicators": {                      # dict, 可选, 框架写入每根 K 线
            "rsi": [{"length": 14}],         # 当天 bar：rsi14
            "macd": [{"fast": 12, "slow": 26, "signal": 9, "alias": "macd"}],
        },
    },
    "required": [                            # list[dict], 可选, 附加数据源
        {"data_key": "stock.finance.quarterly"},
        {"data_key": "macro.cpi"},
    ],
    "min_required_records": 100,             # int, 最少 K 线根数
    # 可选：股票池快捷过滤（sampling / to_sample_list 之前）
    # "stock_list_filter": {
    #     "include": {"market": ["SSE", "SZSE"], "list_status": ["L"]},
    #     "exclude": {"industry": ["银行"]},
    # },
}
```

流水线：`stock_list_filter` → `sampling` → `to_sample_list`。维度：`area` / `industry` / `board` / `market` / `list_status`（同维 OR、多维 AND）。`list_status` 是上市状态，不是 `risk_control` 里的 st。

可用值查库：`python cli.py list stock.area`（或 `industry` / `board` / `market` / `list_status`）；`python cli.py list stock` 一次列出全部；短写 `ls`。

`base.data_key` 决定数据路由模式：

- `stock.kline.daily` → 逐股逐日（entity\_based）

- `market.index.daily` → 全局单份（global）

- 静态表（如行业映射）→ 不按时间遍历（non\_time\_series）

注入序列在 `records`，不在 `ctx`。base 直接取，其它 data key 用 `series`：

```python
today = records.latest  # base 最后一行，前复权
klines = list(records.series())  # 当天及之前
finance = list(records.series("stock.finance.quarterly"))
rsi14 = today.get("rsi14") if today else None  # 单列：{name}{length}；或读 alias
```

指标在 `data.base.indicators` 声明，钩子读 K 线上的字段，不要钩子里再手算一遍。顶层 OHLC 已是前复权。单列默认 `{name}{length}`（`rsi14`）；可写 `alias` 固定字段名。MACD 等多列见 [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)。

## simulation

回测执行配置。

```python
"simulation": {
    "execution": {
        "start_date": "20220101",    # str, 回测起始日期 YYYYMMDD
        "end_date": "20241231",     # str, 回测结束日期 YYYYMMDD
        "mode": "slice_based",      # str, slice_based / entity_based
    },
    "assumption": {
        "template": "custom",       # str, standard / strict / ideal / extreme / custom / none
        "tradability": {
            "monitor_price": "close",
            "enter_price": "next_open",     # next_open / touch / open / close
            "exit_price": "close",           # next_open / open / close / high / low
            "slippage": {"enter_bps": 0.0, "exit_bps": 0.0},
            "edges": {
                "allow_enter_at_limit_up": False,    # 一字涨停不买
                "allow_exit_at_limit_down": False,    # 一字跌停不卖
            },
            "liquidity": {
                "max_participation_rate": None,       # 最大参与率
                "participation_on_exceed": "clip",     # clip / skip
            },
            "delisted_exit_price": "last_tradable_close",  # last_tradable_close / same_tick_close
        },
        "target_check_order": ["check_stop_loss", "check_take_profit", "check_expiration"],
    },
    "risk_control": {
        "skip_enter_when": ["st", "star_st"],    # ST/星ST 不买
        "force_exit_when": ["st"],               # 持仓变 ST 强平
        "pending_enter": {
            "max_wait_open_days": 5,             # 挂单最多等几个交易日
            "max_entry_drift": None,             # 最大入场偏移
            "abort_enter_when": ["st"],          # 挂单期间变 ST 撤单
        },
    },
}
```

### execution.mode 枚举

| 值              | 逻辑               | 适用         |
| -------------- | ---------------- | ---------- |
| `slice_based`  | 按时间切片，每片处理全部股票   | 多股票、中等时间窗口 |
| `entity_based` | 按股票分组，每组独立跑完整时间线 | 少股票、长时间窗口  |

### assumption.template 枚举

| 值          | 说明                  |
| ---------- | ------------------- |
| `standard` | 限价触及买入，收盘监控；一字涨停不买、一字跌停不卖；超参与率裁剪 |
| `strict`   | 同 standard 的涨跌停限制，超参与率则跳过 |
| `ideal`    | 涨跌停也可成交，仍有参与率上限（超限裁剪） |
| `extreme`  | 次日开盘尝试进场，涨跌停可成交，超限跳过 |
| `custom`   | 自定义 tradability 各字段 |
| `none`     | 不设假设                |

### target\_check\_order

止损止盈过期的检查顺序。默认 `["check_stop_loss", "check_take_profit", "check_expiration"]`。调换顺序会影响同日同时触发时的处理结果。

## goal

止盈止损过期规则。策略最核心的配置。

### 简单目标

```python
"goal": {
    "stop_loss": {
        "stages": [
            {"ratio": -0.10, "close_invest": True},   # 亏 10% 全部止损
        ],
    },
    "take_profit": {
        "stages": [
            {"ratio": 0.30, "close_invest": True},     # 涨 30% 全部止盈
        ],
    },
}
```

### 多段目标

```python
"goal": {
    "expiration": {"fixed_window_in_days": 100, "mode": "trading_day"},
    "stop_loss": {
        "stages": [
            {"ratio": -0.20, "close_invest": True},
        ],
    },
    "take_profit": {
        "stages": [
            {"ratio": 0.15, "exit_ratio": 0, "actions": ["set_protect_loss"]},   # 涨 15%：不卖，把止损抬到成本价
            {"ratio": 0.30, "exit_ratio": 0.5},                                   # 涨 30%：卖 50%
            {"ratio": 0.50, "exit_ratio": 0.4, "actions": ["set_dynamic_loss"]}, # 涨 50%：卖 40%，剩余交给动态止损
        ],
    },
    "protect_loss": {"ratio": 0, "close_invest": True},       # 保护性止损：成本价平仓
    "dynamic_loss": {"ratio": -0.15, "close_invest": True},   # 动态止损：从最高点回撤 15% 平仓
}
```

### stage 字段

| 字段             | 类型         | 说明                                                |
| -------------- | ---------- | ------------------------------------------------- |
| `ratio`        | float      | 触发比例。正数止盈，负数止损。与 `custom` 互斥                      |
| `custom`       | str        | 自定义触发条件名。会调用钩子的 `is_stop_loss` / `is_take_profit` |
| `close_invest` | bool       | True = 整笔退出。与 `exit_ratio` 二选一                    |
| `exit_ratio`   | float      | 退出比例（0\~1），相对初始总仓位                                |
| `actions`      | list\[str] | 触发后附加动作：`set_protect_loss`、`set_dynamic_loss`     |

规则：

- `ratio` 和 `custom` 互斥，一个 stage 只能用一个

- `close_invest=True` 时 `exit_ratio` 等于 1.0

- `actions` 里的 `set_protect_loss` 会激活 `goal.protect_loss` 配置

- `actions` 里的 `set_dynamic_loss` 会激活 `goal.dynamic_loss` 配置

### expiration 字段

| 字段                     | 类型  | 说明                                                        |
| ---------------------- | --- | --------------------------------------------------------- |
| `fixed_window_in_days` | int | 持仓多少天后强制平仓                                                |
| `mode`                 | str | `open_day`（开仓日算起）/ `trading_day`（交易日）/ `natural_day`（日历日） |

## sampling

在 `data.stock_list_filter` 之后、`to_sample_list` 之前，对已过滤池做机械缩池 / 抽样。

```python
"sampling": {
    "use_sampling": True,          # bool, 是否采样
    "strategy": "pool",            # str, uniform / stratified / random / pool / blacklist
    "sampling_amount": 500,        # int, 采样数量
    "pool": {
        "stock_ids": ["000001.SZ", "000002.SZ"],  # list[str], pool 模式指定股票
    },
}
```

### sampling.strategy 枚举

| 值            | 说明           |
| ------------ | ------------ |
| `uniform`    | 均匀随机抽样       |
| `stratified` | 分层抽样（按行业/市值） |
| `random`     | 纯随机          |
| `pool`       | 指定股票池        |
| `blacklist`  | 排除指定股票       |

## portfolio

```python
"portfolio": {
    "initial_capital": 1000000,          # int, 初始资金（元）
    "allocation": {
        "mode": "equal_capital",         # str, equal_capital / equal_shares / kelly / custom
        "max_portfolio_size": 10,        # int, 最多同时持有几只
        "max_weight_per_stock": 0.3,     # float, 单只最大仓位比例
        "lots_per_trade": 1,             # int, 每次交易几手（1手=100股，主板规则）
        "kelly_fraction": 0.5,           # float, kelly 模式下的比例
        "skip_trade_when_insufficient": False,  # bool, 资金不足时跳过
    },
    "output": {
        "save_trades": True,             # bool, 保存逐笔成交
        "save_equity_curve": True,       # bool, 保存净值曲线
    },
}
```

### allocation.mode 枚举

| 值               | 说明         |
| --------------- | ---------- |
| `equal_capital` | 等额资金分配     |
| `equal_shares`  | 等股数分配      |
| `kelly`         | 凯利公式分配     |
| `custom`        | 自定义（需实现钩子） |

注意：`lots_per_trade` 默认 1（100股/手），适用于主板和创业板。科创板最低 200 股起，1 股递增。北交所 100 股起，1 股递增。NTQ 当前不按板块区分交易单位。

## scanner

```python
"scanner": {
    "use_strict_previous_trading_day": True,  # bool, 本次是否严格；由扫描入口写入
    "max_cache_days": 10,                  # int, 扫描结果保留天数
    "watch_list": "",                      # str, 关注列表
}
```

后续处理不在策略 settings：改启用 custom 模块内 `post_process/post_processors/<key>/post_processor.json` 的 `is_enabled`（演示见 `userspace/modules/ntq_demo`）。

## fees（已迁出 · 勿再写入 settings）

手续费 / 印花税等**不在**策略 `settings.py`。唯一来源是当前挂载市场的
`market_rules` → `costs.fee_components`（系统「设置 → 数据范围」选默认市场规则后可只读查看）。

常见成分（名称以市场 JSON 为准）：`commission`（可含最低额）、`stamp_duty`（通常仅卖出）、`transfer_fee` 等。
旧模板或 demo 里若仍有根级 `"fees": {...}`，加载时会被框架忽略并剥掉，**改它不会影响回测**。
要调费率：改市场规则，不要改策略 settings。

## 动态 settings

settings.py 是 Python 文件，支持动态逻辑：

```python
import os

settings = {
    "meta": {"key": "rsi_v1"},
    "core": {
        "rsi_threshold": int(os.environ.get("RSI_THRESHOLD", "30")),
    },
}
```

一般用户当 JSON 写。需要动态参数时才用 Python 特性。

## 配置约束规则

1. `meta.key` 改了 = 新策略，历史版本不关联
2. `ratio` 和 `custom` 在一个 stage 内互斥
3. `close_invest=True` 和 `exit_ratio` 二选一，前者等于 `exit_ratio=1.0`
4. `exit_ratio` 的分母是初始总仓位，不是当前剩余仓位
5. `actions` 中的 `set_protect_loss` / `set_dynamic_loss` 需要对应的 `goal.protect_loss` / `goal.dynamic_loss` 配置存在
6. `data.base.data_key` 决定数据路由模式，影响机会盘点阶段的遍历方式
7. `execution.mode` 和 `data.base.data_key` 有联动关系：global 类型的 data\_key 通常配合 `slice_based` 模式
8. `lots_per_trade` 对主板/创业板有效，科创板/北交所的交易单位规则不同
9. `assumption.template` 为 `custom` 时才读取 `tradability` 各字段，其他模板有预设值
10. `target_check_order` 的顺序影响同日多条件触发时的处理优先级

## 钩子与 settings 的对应关系

| settings 字段                        | 对应钩子                                                            | 触发条件                    |
| ---------------------------------- | --------------------------------------------------------------- | ----------------------- |
| `goal.stop_loss.stages[].custom`   | `is_stop_loss(ctx, custom, stage)`                              | stage 用 custom 而非 ratio |
| `goal.take_profit.stages[].custom` | `is_take_profit(ctx, custom, stage)`                            | stage 用 custom 而非 ratio |
| `data.base`                        | `has_opportunity` 里 `data.get(ctx.base_data_key)` | 每日每股调用 |
| `data.required[]`                  | `has_opportunity` 里 `data.get(data_key)` | 每日每股调用 |
| `core` 里的字段                        | 钩子里 `ctx.core["…"]`（或 `.get`） | 手动读取                    |

## 常见配置模式速查

### 模式1：简单固定止盈止损

```python
"goal": {
    "stop_loss": {"stages": [{"ratio": -0.10, "close_invest": True}]},
    "take_profit": {"stages": [{"ratio": 0.30, "close_invest": True}]},
}
```

### 模式2：分批止盈 + 保护性止损

```python
"goal": {
    "stop_loss": {"stages": [{"ratio": -0.20, "close_invest": True}]},
    "take_profit": {
        "stages": [
            {"ratio": 0.15, "exit_ratio": 0, "actions": ["set_protect_loss"]},
            {"ratio": 0.30, "exit_ratio": 0.5},
            {"ratio": 0.50, "exit_ratio": 0.4, "actions": ["set_dynamic_loss"]},
        ],
    },
    "protect_loss": {"ratio": 0, "close_invest": True},
    "dynamic_loss": {"ratio": -0.15, "close_invest": True},
}
```

### 模式3：持仓过期自动平仓

```python
"goal": {
    "expiration": {"fixed_window_in_days": 60, "mode": "trading_day"},
    "stop_loss": {"stages": [{"ratio": -0.10, "close_invest": True}]},
    "take_profit": {"stages": [{"ratio": 0.20, "close_invest": True}]},
}
```

### 模式4：自定义技术指标止损止盈

settings:

```python
"goal": {
    "stop_loss": {"stages": [{"custom": "below_ma20", "close_invest": True}]},
    "take_profit": {"stages": [{"custom": "rsi_overbought", "close_invest": True}]},
}
```

strategy.py:

```python
def is_stop_loss(self, ctx, records, *, custom, stage):
    if custom == "below_ma20":
        klines = records.last(20)
        if len(klines) >= 20:
            ma20 = sum(b["close"] for b in klines) / 20
            return klines[-1]["close"] < ma20
    return False


def is_take_profit(self, ctx, records, *, custom, stage):
    if custom == "rsi_overbought":
        today = records.latest
        rsi = None if today is None else today.get("rsi14")
        return rsi is not None and rsi > 70
    return False
```

---

## 策略钩子怎么写

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

写 `strategy.py` 时：**钩子只返回决策结果；当日数据在显式载荷上，不在 `ctx`。**  
指标在 `settings.data.base.indicators` 声明后写在 K 线字段上，见 [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)。新建策略流程见 [编写策略](../../ntq_knowledge/wiki/wiki/strategy/write_strategy.md)。

导入：

```python
from core.modules.strategy.contracts import (
    CalendarSlice,
    Opportunities,
    Records,
    StrategyContext,
    StrategyHooks,
)
```

实现类挂在模块级（模板已写好），框架按类加载，不要自己 `new` 引擎对象。

---

## 1. 原则（给用户与 AI）

1. **稳定面 vs 当次面**  
   - `ctx`：策略信息、`sample_list`、模式、有效 settings、`ctx.state`（跨日）、`ctx.capture`（本笔归因）。  
   - 当日要操作的对象是钩子**第二个参数**（`records` / `calendar_slice` / `opportunities`）。

2. **不要手建 `Opportunity`**  
   `is_opportunity` 只返回 `True`/`False`；框架用当日 bar 建机会。`select_portfolio_entries` 只返回入参里已有的 `Opportunity` 实例，不返回 id、不返回仓位。

3. **序列统计挂在 `Series`，跨键/持仓挂在 `Records`**  
   横截面与选仓载荷只做轻量导航，不做排序打分引擎。

4. **缺数据返回温和结果**  
   工具在缺字段 / 窗口不足时给 `None` / `False` / `[]`，钩子里自行判断，不要假设字段一定存在。

5. **复权**  
   K 线顶层价字段一般是前复权。goal 钩子里 `position` 同时有 `entry_price`（裸）与 `entry_price_hfq`；`unrealized_pnl_pct` 默认用裸价，要比 hfq 时显式换字段。

---

## 2. 钩子一览

| 钩子 | 必须 | 何时调用 | 返回 |
| --- | -- | --- | --- |
| `to_sample_list(ctx, stock_list)` | 否 | 回测开始前一次（指纹前） | 股票 id 序列；与入参取交后进 `ctx.sample_list` |
| `on_calendar_slice(ctx, calendar_slice)` | 否 | 仅 `slice_based`，每个日历日 | 进入 `is_opportunity` 的 id 列表 |
| `is_opportunity(ctx, records)` | **是** | 每日每股 | `bool` |
| `is_new_opportunity(ctx, *, previous, gap)` | 否 | 仅价格回放 | `bool`（是否开新段） |
| `select_portfolio_entries(ctx, opportunities)` | 否 | 组合入场、机会多于槽位时 | `Sequence[Opportunity]` |
| `is_stop_loss(ctx, records, *, custom, stage)` | 否 | goal 段声明了 `custom` | `bool` |
| `is_take_profit(ctx, records, *, custom, stage)` | 否 | 同上 | `bool` |

未覆盖的可选钩子走框架默认；`select_portfolio_entries` 未覆盖时用 settings 的 `opportunity_selection`，**不会**调用基类空实现。

### `StrategyContext`（每个钩子相同）

| 成员 | 用途 |
| --- | --- |
| `ctx.info` | 策略 key / path 等 |
| `ctx.sample_list` | 本回测股票池（只读视图） |
| `ctx.mode` | `entity_based` / `slice_based` |
| `ctx.base_data_key` | 主数据键，通常 `stock.kline.daily` |
| `ctx.core` | `settings.core` 私有参数（拷贝）；门槛、窗口等优先读这里 |
| `ctx.effective_settings` / `effective_settings_dict()` | 完整有效配置 |
| `ctx.state` | **跨日**可变袋（替代旧 remember） |
| `ctx.capture(key, value)` | **本笔**写入 `signal_snapshot`（归因） |

---

## 3. `Records` — 一只股、当日 as-of

`is_opportunity` / `is_stop_loss` / `is_take_profit` 的主载荷。

### 字段

| 字段 | 内容 |
| --- | --- |
| `entity_id` | 股票 id |
| `entity_info` | 股票元信息（名称、行业等，视装载而定） |
| `items` | `{data_key: [row, …]}`，行为 dict |
| `base_data_key` | 主序列键 |
| `position` | 仅 goal 钩子：见下 |

### 取序列

```python
today = records.latest                 # base 最后一行 dict 或 None
rows = records.last(20)
weekly = records.series("stock.kline.weekly")
finance = list(records.series("stock.finance.quarterly"))
```

base 快捷：`latest` / `first` / `get_by_date` / `index_of` / `last_index_of` / `last(n)` —— 与 `series()` 上同名方法一致。

### Records 自身工具（跨键 / 实体 / 持仓）

| 方法 | 说明 |
| --- | --- |
| `has(data_key)` | 该键非空 |
| `keys()` | 非空 data key 列表 |
| `field(name, data_key="")` | 最新一行数值字段 |
| `info(key, default=None)` | 读 `entity_info` |
| `in_position` | `remaining_ratio > 0` |
| `unrealized_pnl_pct(price_field="close", *, entry_field="entry_price")` | 浮盈比例；无持仓 → `None` |
| `holding_bars()` | 入场日至 as-of 根数（需 `position.entry_date`） |
| `align(other_key, *, as_of=None)` | 把其它键对齐到 base 最新日（精确日，否则最近不晚于） |
| `both_rising(field, key_a="", key_b=...)` | 两路同时上涨 |
| `crossed_on(data_key, field_a, field_b, *, below=False)` | 指定键上的穿越 |

**序列统计不要在 Records 上再找一遍**，用：

```python
s = records.series()           # 或 series("其它键")
s.min_of("close", 20)
s.crossed_above("close", "ma20")
s.find_valleys(order=2)
```

### `position`（goal 钩子）

| 键 | 含义 |
| --- | --- |
| `entry_date` | 入场日 |
| `entry_price` | 裸价入场 |
| `entry_price_hfq` | 复权入场 |
| `basis` | hfq 收益分母 |
| `remaining_ratio` | 剩余仓位比例 |

机会盘点/扫描里的 `Records` 通常**没有** `position`。

---

## 4. `Series` — 一条 data key 的序列

行是 dict；OHLC / 指标都是同行字段（如 `close`、`rsi14`、`ma20`）。

### 取行

`latest` / `first` / `get_by_date` / `index_of` / `last_index_of` / `last(n)` / 下标与迭代。

### 窗口与穿越

| 方法 | 说明 |
| --- | --- |
| `at(field, index=-1)` | 单点数值 |
| `min_of` / `max_of` / `mean_of(field, n)` | 末尾 n 根（跳过非法点） |
| `pct_change(field="close", n=1)` | 相对 n 根前的涨跌幅 |
| `crossed_above` / `crossed_below(a, b, *, lookback=1)` | `b` 可以是字段名或常数 |
| `rising` / `falling(field, n=1)` | 近 n 段同向 |
| `streak(field="close")` | 连续涨为正、跌为负 |

### 波段

| 方法 | 说明 |
| --- | --- |
| `find_peaks(field="high", order=2)` | 严格局部峰 |
| `find_valleys(field="low", order=2)` | 严格局部谷 |
| `swing_points(order=2)` | 峰谷合并、按时间排序 |
| `to_trend(...)` | 相邻摆动点连成 `up`/`down`/`flat` 段 |

返回点形如 `{"index", "date", "value", "kind"}`；趋势段含 `start_index`/`end_index`/`direction` 等。

### K 线结构

| 方法 | 说明 |
| --- | --- |
| `body` / `upper_wick` / `lower_wick` / `true_range` | 单根（可传 `index`） |
| `is_bullish` / `is_bearish` | close vs open |
| `breakout_above(field="high", n=20)` | 最新 close 突破前 n 根高点 |
| `breakdown_below(field="low", n=20)` | 对称 |
| `gap()` | `{kind, pct, delta}`，`kind` 为 `up`/`down`/`none` |
| `retracement(*, from_peak=True, order=2)` | 相对最近一波 swing 的回撤比例 |

实现：`core/modules/strategy/.../hook_params/series_ops.py`；`Series` 上为薄封装。

---

## 5. `CalendarSlice` — 横截面（轻量）

仅 `on_calendar_slice`。日期默认不进 `flags`；需要时用 `as_of`。

| 成员 | 说明 |
| --- | --- |
| `ids()` / `len` / `count` | 当日实体 |
| `has(entity_id)` | 是否在片中 |
| `records_of(entity_id)` | 取该股 `Records` |
| `iter_records()` | 按 id 顺序 yield `Records` |
| `as_of` | 当日日期字符串 |
| `is_period_start` 等 | 月/年开收盘旗标（见类型） |
| `flags` | 可见旗标（**不含** `as_of_date`） |

不要在这里做全市场因子排序；挑 id 或简单规则即可：

```python
def on_calendar_slice(self, ctx, calendar_slice: CalendarSlice) -> list[str]:
    if not calendar_slice.is_first_open_of_month:
        return []
    return calendar_slice.ids()  # 或自行过滤
```

---

## 6. `Opportunities` — 选仓（轻量）

仅 `select_portfolio_entries`。排序/打分优先用 settings 的 `opportunity_selection`；钩子覆盖时自己写逻辑。

| 成员 | 说明 |
| --- | --- |
| 迭代 / `len` / `get(opportunity_id)` / `to_ids()` | 基本集合 |
| `remaining_slots` | 剩余槽位 |
| `held_ids` / `is_held(entity_id)` | 已持有 |
| `entity_id(opp)` / `entities()` | 股票 id |
| `head(n)` | 前 n 个（**到达序，不排序**） |
| `exclude_held()` | 去掉已持仓，保持到达序 |
| `account` | 原始快照 dict |

```python
def select_portfolio_entries(self, ctx, opportunities: Opportunities):
    picked = opportunities.exclude_held()
    return picked[: opportunities.remaining_slots]
```

必须返回 **Opportunity 对象**，不要返回股票 id 字符串。

---

## 7. 常见写法

### RSI 超卖 + 归因

```python
def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool:
    rsi = records.field("rsi14")
    if rsi is None or rsi >= 30:
        return False
    ctx.capture("rsi", rsi)
    ctx.capture("close", records.field("close"))
    return True
```

### 均线金叉（用 Series）

```python
def is_opportunity(self, ctx, records: Records) -> bool:
    s = records.series()
    if not s.crossed_above("ma5", "ma20"):
        return False
    ctx.capture("close", s.at("close"))
    return True
```

### 日线 + 周线共振

```python
def is_opportunity(self, ctx, records: Records) -> bool:
    if not records.has("stock.kline.weekly"):
        return False
    if not records.both_rising("close", key_b="stock.kline.weekly"):
        return False
    weekly = records.align("stock.kline.weekly")
    ctx.capture("weekly_close", None if weekly is None else weekly.get("close"))
    return True
```

### 自定义止盈（持仓浮盈）

```python
def is_take_profit(self, ctx, records, *, custom, stage) -> bool:
    if custom != "pnl_20":
        return False
    pnl = records.unrealized_pnl_pct()  # 默认裸价
    return pnl is not None and pnl >= 0.20
```

---

## 8. 反模式

| 不要 | 要 |
| --- | --- |
| 在 `ctx` 上找当日 K 线 | 用 `records` / `calendar_slice.records_of` |
| `len(records)` / `s.at(-1)` / `s.mean_of(-20)` | 条数靠 `min_required_records`；`s.at("close")` / `s.mean_of("close", 20)`（见 [use_strategy_hooks.md](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)） |
| 手写 RSI/EMA 循环 | settings 声明指标，读字段 |
| `is_opportunity` 里 `Opportunity(...)` | 只返回 `bool` |
| `select_portfolio_entries` 返回 id 列表 | 返回 `Opportunity` |
| 在 `CalendarSlice`/`Opportunities` 上做复杂打分框架 | 简单滤 + settings 排序，或钩子内手写几行 |
| 把跨日状态塞进 `capture` | 跨日用 `ctx.state`，归因用 `capture` |
| `slice_based` 里用未声明的长回望（如 `pct_change(250)`、手写均线窗口） | 把回望根数写进 `data.min_required_records`、指标 `length` 或 `core` 的 lookback。框架只保证声明过的历史；窗内「有多少根用多少根」会随片宽变，同数据多次结果可能不同 |

---

## 相关

- [编写策略](../../ntq_knowledge/wiki/wiki/strategy/write_strategy.md) — 模板、settings 骨架  
- [配置策略 settings](../../ntq_knowledge/wiki/wiki/strategy/config_strategy_settings.md) — 字段说明  
- [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md) — 指标字段命名  
- 模块 API：`core/modules/strategy/API.md`（contracts 表）  
- 设计背景：`core/modules/strategy/docs/notes/HOOKS_REDESIGN_0_6_0.md`

---

## 如何跑回测

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

## 快速开始

```bash
# 一次跑完机会盘点、价格、资金
python cli.py sim

# 指定策略（用 meta.key，或磁盘相对路径）
python cli.py sim --strategy random_v1

# 忽略缓存，写入同一 version 目录
python cli.py sim -f
```

`sim` 才是一次跑完三层回测。报告在 `{strategy}/results/simulations/`，没有 `reports/`。

概念上的四步见 [如何跑回测](../../ntq_knowledge/wiki/wiki/strategy/run_backtest.md)。CLI `sim` **不包含**决策者（`sd`）。

## 分步执行

| 命令                                    | 缩写   | 说明 |
| ------------------------------------- | ---- | -------- |
| `python cli.py strategy_enumerate`    | `se` | 第一步：机会盘点 |
| `python cli.py strategy_price_factor` | `sp` | 第二步：单笔模拟 |
| `python cli.py strategy_portfolio`    | `so` | 第三步：组合模拟 |
| `python cli.py strategy_simulate`     | `sim` | 机会盘点 → 价格 → 资金 |
| `python cli.py strategy_decision`     | `sd` | 第四步：决策者回放 |

### 分步示例

```bash
python cli.py se --strategy random_v1
python cli.py sp --strategy random_v1
python cli.py so --strategy random_v1
python cli.py sp -f --strategy random_v1
```

## 全局参数

| 参数                | 说明 |
| ----------------- | ----------- |
| `--strategy NAME` | 策略 `meta.key` 或相对 `userspace/strategies/` 的路径 |
| `-f`              | 忽略缓存；同指纹仍写入原 version，不是新开一个 |
| `--verbose`       | 详细日志        |

## 执行流程

```
s (simulate)
  ├── 若缺机会盘点 → se (enumerate)  → enum/
  ├── sp (price_factor)         → price/
  └── so (portfolio)            → portfolio/
sd 是决策者，基于已有机会盘点版本交互回放。
```

产物在同一个版本目录下（**没有** `reports/`）：

```
{strategy}/results/simulations/{version_id}/
  enum/
  price/
  portfolio/
```

## 缓存机制

- 指纹没变（settings 白名单 + 股票池 + 环境一样）会命中已有版本

- `-f` 强制重算，但仍落在同一 version

- 只改 `meta`、`is_enabled` 等非 effective 字段不会换版本

## 输出

每步结束后终端有摘要，完整报告在版本目录。策略回测 version **没有**列表 CLI；`python cli.py v` 只打印 NTQ 核心版本。目录在 `{strategy}/results/simulations/`，日常在制定策略工作台看图。各步看哪些表见 [如何读回测报告](../../ntq_knowledge/wiki/wiki/strategy/read_backtest_report.md)。

## 常见操作

| 场景              | 命令 |
| --------------- | -------------------------------------------- |
| 第一次跑策略          | `python cli.py sim --strategy my_strategy`     |
| 改了 settings 后重跑 | `python cli.py sim -f --strategy my_strategy`  |
| 只想看有没有机会        | `python cli.py se --strategy my_strategy`    |
| 删一个版本           | `python cli.py sdv --strategy my_strategy:3` |

MACD / RSI 怎么写再怎么跑，见 [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)。新建策略见 [编写策略](../../ntq_knowledge/wiki/wiki/strategy/write_strategy.md)。

---

## 怎么读回测报告

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

回测拆成几步，就是为了**分层诊断**。先看当前步右侧「回测报告」，标题旁的问号是指标说明。概念见 [怎么读回测报告](../../ntq_knowledge/wiki/wiki/strategy/read_backtest_report.md)。

每步报告通常先有 **逐股样本** 表，下面是全局块。机会盘点和价格回测：点股票代码进入单股 K 线（机会点或买卖点）。投资模拟：有逐股盈亏表，不下钻 K 线。

## 机会盘点报告

问的是：**策略有没有找到机会？机会是否太稀、太扎堆、买不到？**

| 先看 | 含义 |
| --- | --- |
| 机会总数 / 完整度 | 样本够不够、有多少没走完目标 |
| 触发机会的股票占比、平均每股机会数、每股机会数分布图 | 是分散还是少数股票在贡献 |
| 平均间隔、持续天数、分散度 | 节奏密不密、好不好安排资金 |
| 一字涨停无法买入 / 一字跌停无法卖出 | 信号在规则下能不能成交 |
| 逐股表 | 对照总指标；点代码看 K 线上的机会标记 |

机会很少或全挤在几只股票上：先改 `is_opportunity` 或股票池，不要先调仓位。完整度低：回测窗口可能太短，或持仓周期相对结束日太长。

## 价格回测报告

问的是：**假设每笔都能按规则成交（还没有资金上限），单笔赚不赚？**

| 先看 | 含义 |
| --- | --- |
| 胜率、平均每笔 ROI、平均持有时长 | 信号质量；胜率要配盈亏幅度，避免小赢大亏 |
| 年化收益（自然日） | 线性折算，**偏乐观**，且短窗口会被放大；账户表现以投资模拟为准 |
| 总投资次数、覆盖股票、未完成持仓 | 样本和尾仓 |
| 成交跳过统计 | 涨跌停或状态规则跳过了多少笔 |
| 盈亏次数、平均盈利、ROI 分位图 / 分布 | 收益是否靠极端几笔；分布只含按 goal 退出的交易 |
| 逐股表（默认按 ROI 降序） | 点代码看买卖点 |

这里好看、投资模拟却很差：多半是仓位、现金、冲突或手续费的问题，不是信号本身。跳过很多：对照 `simulation.assumption` 和涨跌停规则。

## 投资模拟报告

问的是：**有限资金下账户能不能活、回撤能不能接受？**

| 先看 | 含义 |
| --- | --- |
| 资金结果总览：最终总资产、总收益率、资产与回撤曲线 | 最接近账户结果 |
| Calmar / 夏普 / Sortino | 收益相对回撤或波动；**夏普怎么算**见 [资金层夏普怎么算](../../ntq_knowledge/wiki/wiki/strategy/strategy_portfolio.md) |
| 交易质量：次数、胜率、总盈亏、单笔平均盈亏 | 赚得稳不稳 |
| 仓位与资金利用率：平均持仓数、满仓天数、现金占比、平均/最高资金利用率 | 长期满仓或长期闲置 |
| 风险结构：最大回撤、回撤持续、连续亏损 | 能不能执行纪律 |
| 股票集中度：前 5 贡献占比、收益离散 | 是不是靠几只股票 |
| 成交跳过 | 资金层假设下买不到、卖不出、或被参与率裁剪 |

总收益高但最大回撤很大：策略可能不适合你，不必再堆杠杆。前 5 贡献过高：机会盘点层已经很集中，或组合一直重仓同一批。

## 怎么对应到改哪

| 你看到的问题 | 先动哪 |
| --- | --- |
| 几乎没机会 / 太集中 | 机会盘点：钩子、股票池、`min_required_records` |
| 有机会但单笔 ROI 差、跳过多 | 价格层：goal、成交假设、复权口径（信号用前复权，ROI 用后复权） |
| 单笔还行，账户回撤大、经常满仓 | 投资模拟：初始资金、分配、手续费 |
| 程序化组合和你的直觉差很多 | 决策模拟：在已有机会盘点上自己选 |

版本对比：同一策略留多个 version，用顶栏恢复历史配置或对比报告，不要混着改很多处再一次下结论。

---

## 策略工作台用法

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

主路径是 Web：**制定策略**（`/strategy-design`）。CLI 也能跑回测，但日常调参、看图、对比版本以界面为准。

## 前置条件

- 已安装，能打开 UI
- 至少有一个策略目录（安装后的 demo，或你新建的）

界面**不能**从模板点一下就生成新策略。新建用 CLI，或导入别人的策略包。

```bash
python cli.py -n my_rsi_strategy
```

会在 `userspace/strategies/my_rsi_strategy/` 放下 `strategy.py` 和 `settings.py`。把 `meta.key` 从 `empty_strategy` 改成 `my_rsi_strategy`。刷新制定策略列表即可看到。写钩子见 [如何编写策略](../../ntq_knowledge/wiki/wiki/strategy/write_strategy.md)。MACD / RSI 见 [用技术指标](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)。

## 选策略

1. 导航点 **制定策略**
2. 按归类筛选或按名称搜索
3. 点标题进入（例如 demo 里的 RSI 超跌反弹）
4. 列表也可 **导入策略包** / **导出**

进入后四块：

| 区域 | 做什么 |
| --- | --- |
| 顶栏 | 名称、当前 version 胶囊、固定、打开文件夹、恢复历史配置、导出 |
| 左侧配置 | 改 `settings.py` 里暴露的参数（日期、goal、资金、成交假设等） |
| 执行 | 当前步 **开始模拟** / **重新模拟** |
| 右侧报告 | 该步跑完后的图和表 |

点 **打开文件夹** 去改 `strategy.py`。UI 只调代码里已经暴露的参数，不能在网页里改 `is_opportunity`。

## 四步怎么走

顶栏步骤条：

1. **机会盘点** — 股票池里有没有信号、分布如何
2. **价格回测** — 按 1 股、先看单笔能不能抓住波动
3. **投资模拟** — 带初始资金、仓位、手续费，看账户
4. **决策模拟** — 你自己选谁、买多少；要先完成机会盘点 **和** 投资模拟

改了核心参数（阈值、数据依赖等）后，回到**机会盘点**重跑。点开始模拟会把当前编辑器写回 `settings.py` 再跑。指纹变了才开新磁盘 version，方便对比。

第四步是人机回放，不走「开始模拟」那套并行回测。操作细节见 [使用决策者模式](../../ntq_knowledge/wiki/wiki/strategy/decision_maker.md)。

跑完看图见 [如何读回测报告](../../ntq_knowledge/wiki/wiki/strategy/read_backtest_report.md)。命令行等价命令见 [运行回测](../../ntq_knowledge/wiki/wiki/strategy/run_backtest.md)。

## 验证

- 当前步状态变成已完成，右侧出现对应报告
- 顶栏 version 胶囊有编号；改白名单字段再跑会换 version
- 磁盘上 `userspace/strategies/{name}/results/simulations/` 出现该 version 目录

## 常见坑

- **逻辑不在 UI 里。** 改选股条件请编辑 `strategy.py`，保存后再回界面重跑机会盘点。
- **扫描用的是磁盘上当前的 `settings.py`。** 没有单独的「发布」步骤。调完参数再去导航 **策略选股**。
- 历史 version 若提示仅供查阅：环境变了（升级或钩子源码改了），报告仍可看，不能在这个旧目录上继续跑。
- 额度满时新回测会先被拒绝，不会悄悄删结果；可删未固定的旧 version，或到设置 → 数据范围调保留份数。

---

## 决策者模式

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

## 什么是决策者模式

决策者模式让你在机会盘点产出的机会基础上，逐日推进，自己决定"选谁"和"买多少"，走完后和程序化组合对比。

简单说：**把你的判断替代代码的判断，看看人和策略谁做得更好。**

## 前提条件

- 已经完成机会盘点（`se`）。决策者只读机会盘点结果

- 组合模拟（`so`）用于走完后对比，不是启动前置条件

- 策略的 `goal`、`portfolio` 设置在决策者模式中不可更改；费率来自 `market_rules`，也不在此改

## 启动会话

```bash
# 默认进入当前 settings.py 命中的 version
# 未完成 0 局 → 新开一局
# 未完成 1 局 → 续上
# 未完成 ≥2 局 → 列出让你选
python cli.py sd

# 指定策略
python cli.py sd --strategy random_v1

# 指定旧版本
python cli.py sd --version 3

# 新开一局（不论是否有未完成局）
python cli.py sd --new-session

# 续指定旧局
python cli.py sd --session 1
```

## 会话管理

| 命令                                       | 缩写    | 说明         |
| ---------------------------------------- | ----- | ---------- |
| `python cli.py strategy_decision`        | `sd`  | 开始/继续决策者会话 |
| `python cli.py strategy_decision_list`   | `sdl` | 列出所有会话     |
| `python cli.py strategy_decision_delete` | `sdd` | 删除一个会话     |

### 列出会话

```bash
python cli.py sdl --strategy random_v1
python cli.py sdl --version 3
```

### 删除会话

```bash
python cli.py sdd --session 1
python cli.py sdd --session 2 --version 3
```

## 会话磁盘布局

```
{strategy}/results/simulations/{vid}/
  enum/          # 机会盘点结果（只读）
  price/         # 价格因子结果（只读）
  portfolio/     # 组合模拟结果（只读）
  decision/
    meta.json
    {dm_id}/
      session.json    # 会话状态（支持断点恢复）
```

## 交互流程

进入决策者 REPL 后：

1. **时间推进**：时钟在有 event 的日子暂停

   - 新机会出现

   - 持仓目标成交（卖出）

2. **你的决策**：

   - 从当日所有机会中选哪些进入组合

   - 决定每只投入多少股数（按市场手数步进）

3. **纪律自动执行**：你买入后，止盈止损过期由框架按 `goal` 配置自动执行，你不能干预

## 你能做什么

- **选谁**：从当日机会列表中选择

- **买多少**：决定股数（按最小手数步进）

## 你不能做什么

- 改变策略的止盈止损配置

- 中途手动卖出

- 加仓

- 打破资金分配规则（现金、持仓上限）

## 对比报告

走完后产出和组合层同结构的报告，再和程序化组合对比（下表为示意数字）：

| 指标   | 你 vs 策略         |
| ---- | --------------- |
| 胜率   | 你 60% vs 策略 55% |
| ROI  | 你 12% vs 策略 8%  |
| 持仓时长 | 你 15天 vs 策略 20天 |

## 断点恢复

会话支持断点恢复——中断后下次 `sd` 可以继续。系统自动保存会话状态到 `session.json`。

## 设计边界

- 决策者模式**不进指纹缓存**——它是基于已有机会盘点版本的交互回放，不是回测三步之一

- 复用组合层的成交规则（费用、手数、流动性、组合上限）

- 持仓时长按交易日计算（不是自然日）

---

## 资金层夏普怎么算

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

问「NTQ 里夏普是怎么算的 / 如何实现」时，指的是**投资模拟（组合 / 资金层）报告**里的夏普，不是机会盘点或价格回测里的单笔指标。

## 一句话

每个交易日把账户按市价盯市 → 算日收益率 → 减去无风险 → 均值 / 样本标准差 → 再乘 √252 年化。

## 公式（夏普）

```text
夏普 = mean(r − rf) / sample_std(r − rf) × √252
```

- `r`：日频盯市后的账户日收益  
- `rf`：无风险日利率，来自**隔夜 SHIBOR**（`one_night`），按年化百分数折成日利率  
- 样本标准差；交易日少于 2 或波动≈0 时报告显示为「—」

Sortino 同理：分子仍是超额收益均值，分母用下行波动；上涨日贡献 0，分母按全部交易日段数。

## 关键口径（避免误解）

- 夏普属于**整份账户**，不是单笔机会、也不是价格层单笔 ROI。  
- 净值曲线是**每个开市日盯市**，不是只在成交换日记点再硬乘 √252（旧口径已废弃）。  
- 盯市用成交后的持仓 + 持仓期内后复权收盘；现金利息**不**加回净值，只进夏普/Sortino 的无风险扣减。  
- Calmar 仍是区间总收益 / 最大回撤（同一条盯市曲线），不是年化 Calmar。

## 出现在哪一步

回测第三步「投资模拟 / 组合模拟」的资金报告。先有成交回放，再在写报告前做盯市与风险比计算。

## 快捷落点

| 类型 | 位置 |
|------|------|
| 产品说明 | 本文；组合概念见 [怎么读回测报告](../../ntq_knowledge/wiki/wiki/strategy/read_backtest_report.md) |
| 模块 | `modules.strategy` · portfolio 资金模拟 |
| 算法说明（开发） | `core/modules/strategy/core/engines/portfolio/docs/DAILY_MTM_RISK_RATIOS.md` |
| 核心计算 | `core/modules/strategy/core/engines/portfolio/report_manager/capital_metrics.py` |
| 模拟器 | `core/modules/strategy/core/engines/portfolio/simulator.py`（成交回放；盯市在报告阶段） |

## 自己怎么核对

1. 跑完投资模拟，打开资金报告看夏普字段。  
2. 需要公式细节时读上表「算法说明」文档。  
3. 不要用机会盘点或价格层数字去「拼」出一个账户夏普。
