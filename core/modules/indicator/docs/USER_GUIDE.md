# Indicator — 用户指南

**模块：** `modules.indicator` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

`Indicator 是技术指标计算器——给 K 线，算 MA、RSI、MACD、KDJ 等。`
相关：[README.md](../README.md) · [API.md](../API.md) · [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 功能总览

- 给一串 K 线，算出常用技术指标：MA、EMA、RSI、MACD、布林带、ATR、KDJ（随机指标）、ADX、OBV 等
- 底层用的是社区维护的 `pandas-ta-classic`，公式和市面上多数看盘软件一致
- 既可以在策略配置里"声明"，也可以在分析脚本里"手动调"
- 多列指标（MACD、布林带）会返回一组序列，单列指标（MA、RSI）返回一条序列
- 内置批量计算：一次给一组指标配置，共享同一份 K 线，比逐个算快

## 配置说明

无用户可配项（模块本身）。但在**策略层**有一段和它强相关的配置：

| 配项 | 在哪配 | 默认值 | 说明 |
|------|--------|--------|------|
| `data.indicators` | 策略的 `settings.py` / `settings.yaml` | 无 | 声明本策略需要哪些指标（名称 + 参数 + 别名），回测时框架自动算好塞进每根 K 线 |

不写 `data.indicators` 的话，策略拿到的 K 线只有原始 OHLCV，不会附带指标列。

## 常见使用方式

### 场景 1：在策略 settings 里配指标

1. 打开策略的 settings 文件。
2. 在 `data.indicators` 下加一条：`name` 填指标名（如 `rsi`）、`params` 填参数（如 `length=14`）、可选 `alias` 给列起名。
3. 启动回测后，每根 K 线行里会自动多出一列（默认列名形如 `rsi14`），策略逻辑直接用。

### 场景 2：在分析脚本里手动算一次

1. 先从 `data_manager` 拿一段 K 线（带 OHLCV）。
2. 调 Indicator 的对应方法，例如要 20 日均线就调 MA、要 14 日 RSI 就调 RSI。
3. 拿到的是一个和 K 线等长的列表（前面 `length-1` 个位置会是空值，这是正常的）。

### 场景 3：看多列指标（MACD、布林带）

1. 调对应的 MACD / 布林带方法。
2. 返回是字典：MACD 给 `MACD` / `MACD_signal` / `MACD_hist` 三组序列；布林带给上 / 中 / 下轨。
3. 自己挑需要的序列用。

### 场景 4：策略里要一组指标，批量算

1. 把指标配置写成一个 dict（名称 → 参数）。
2. 用批量入口，一次传入 K 线和这份配置。
3. 返回每个指标的结果，共享了同一份 K 线预处理，比逐个算更快。

### 场景 5：看看本机环境支持哪些指标

1. 调"列出所有指标"的入口。
2. 拿到当前 `pandas-ta-classic` 暴露的全部指标名。
3. 想查某个指标的参数说明，用"查看指标帮助"入口。

## 常见坑与注意事项

- **前面几个值是空：** 指标都有"暖机长度"。20 日均线的前 19 个位置必然是空值，不是 bug。策略里要判空。
- **指标名拼错会静默返回 None：** 模块对失败的处理是记日志 + 返回 `None`，不抛异常。写完指标名先用"列出所有指标"确认拼写。
- **多列指标当单列用：** MACD、布林带返回的是字典，不是列表。直接拿去 `len()` 或下标会出错，要先取子序列。
- **K 线必须含 OHLC，部分指标还要 volume：** 只给 `close` 算不了 ATR、OBV 这类。从 `data_manager` 拿的 K 线默认字段是齐的；自己造数据时别漏。
- **改了指标参数但策略结果没变：** 检查是不是策略 settings 里 `data.indicators` 还在用旧参数；脚本里手动算的结果和策略 settings 算的是两条路径，互不影响。

## 相关文档

- [概览 README](../README.md)
- [公开 API](../API.md)
- [架构](./ARCHITECTURE.md)
- [术语表](../glossary.yaml)
- [快速上手](../QUICKSTART.md)

---

## 在策略/标签中使用指标

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

正路：**在 `settings.py` 的 `data.base.indicators` 里声明**，机会盘点/扫描时框架算好写回每根 K 线。钩子只读字段，不要手写 EMA，不要对 dict 列表做减法。

K 线是 dict 列表。序列在 `records`（穿越、窗口等见 [策略钩子与载荷工具](../../ntq_knowledge/wiki/wiki/strategy/strategy_hooks.md)）：

```python
today = records.latest
klines = list(records.series())
```

顶层 `close` 已是前复权。图表和决策者默认只带 **声明过的** 指标。

## 声明之后读哪个字段

| 声明 | 当天 bar 上的字段 |
| --- | --- |
| `"ma": [{"length": 20}]` | `ma20`（`{name}{length}`；参数必须用 `length`，不要用 `window`） |
| `"rsi": [{"length": 14}]` | `rsi14`（`{name}{length}`） |
| `"ma": [{"length": 5, "alias": "fast_ma"}]` | `fast_ma`（有 `alias` 时只认 alias） |
| `"macd": [{"fast": 12, "slow": 26, "signal": 9, "alias": "macd"}]` | 三列：见下表 |

**`alias`（推荐多参数 / 多列指标用）：** 写在该条参数 dict 里，不参与计算。单列落盘名 = `alias`；多列 = `{alias}_{ta列名小写}`。同一 `settings` 里 `alias` 与可预知的默认名（如 `ma20`）不可重复，也不能叫 `close` 等行情字段。

MACD 推荐声明（带 `alias`）：

| 含义 | 字段 |
| --- | --- |
| DIF / MACD 线 | `macd_macd_12_26_9` |
| DEA / 信号线 | `macd_macds_12_26_9` |
| 柱（DIF−DEA） | `macd_macdh_12_26_9` |

不写 `alias` 时多列直接用 ta 列名小写（如 `macdh_12_26_9`）。改了 fast/slow/signal，列名里的数字会变。

钩子里再调 `Indicator.macd(klines)` 也能算，但图表不画未声明的指标。需要临时试算时：`from core.modules.indicator import Indicator`。

## MACD 金叉（可复制）

金叉：柱从 ≤ 0 上穿到 > 0（等价于 DIF 从下穿过 DEA）。

1. `python cli.py -n macd_golden_cross`，立刻把 `meta.key` 改成 `macd_golden_cross`（模板仍是 `empty_strategy`）。

2. **同一份** `settings.py` 里改 `settings` 这一个字典（不要另起 `meta = {}` / `data = {}`）。`data` 块写成：

```python
"data": {
    "base": {
        "data_key": "stock.kline.daily",
        "params": {},
        "indicators": {
            "macd": [{"fast": 12, "slow": 26, "signal": 9, "alias": "macd"}],
        },
    },
    "min_required_records": 60,
    "required": [],
},
```

模板里的 `goal` / `simulation` / `portfolio` 留着（费率在 `market_rules`，不在策略 settings）。

3. `strategy.py`：

```python
from __future__ import annotations

from core.modules.strategy.contracts import Records, StrategyContext, StrategyHooks

MACD_LINE = "macd_macd_12_26_9"
MACD_SIGNAL = "macd_macds_12_26_9"
MACD_HIST = "macd_macdh_12_26_9"


class MacdGoldenCrossStrategy(StrategyHooks):
    def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool:
        klines = records.last(2)
        if len(klines) < 2:
            return False

        prev, curr = klines
        prev_hist, curr_hist = prev.get(MACD_HIST), curr.get(MACD_HIST)
        if None in (prev_hist, curr_hist):
            return False
        if not (prev_hist <= 0 and curr_hist > 0):
            return False

        ctx.capture("macd", curr.get(MACD_LINE))
        ctx.capture("signal", curr.get(MACD_SIGNAL))
        ctx.capture("hist", curr_hist)
        ctx.capture("close", curr.get("close"))
        return True
```

4. 跑回测：`python cli.py sim --strategy macd_golden_cross`。或导航 **制定策略**。报告在 `{strategy}/results/simulations/{vid}/`，没有 `reports/`。

## RSI 超卖

settings 的 `data.base.indicators`：`{"rsi": [{"length": 14}]}`。钩子：

```python
today = records.latest
if today is None:
    return False
rsi = today.get("rsi14")
if rsi is None:
    return False
ctx.capture("rsi", rsi)
return rsi < 30
```

## 常见翻车

| 错法 | 对法 |
| --- | --- |
| 钩子里手写 EMA / `Indicator.macd`，settings 不声明 | `data.base.indicators` 声明，钩子读 K 线字段 |
| 读 `ma_ma20` / 用 `window` | `length` + 读 `ma20`，或设 `alias` 后读 alias |
| 两个指标共用同一 `alias` | 每个实例唯一 `alias` |
| `meta = {}`、`data = {}` 当两个顶层变量 | 只有一个 `settings = { "meta": ..., "data": ... }` |
| `ctx.data("stock.kline.daily")` | `records.series()` / `records.latest` |
| 只改 `meta`，其余删光 | 用模板写全 |
| 把别的 CLI 缩写当回测 | `python cli.py sim --strategy 目录或key` |
| 报告写在 `reports/` | `{strategy}/results/simulations/{vid}/` |
| `-n` 之后仍用 `empty_strategy` | 改 `meta.key` 与目录名一致 |
