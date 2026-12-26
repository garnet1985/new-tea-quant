# 性能测试用例 — 回测引擎

**模块：** `modules.backtest_engine` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

**位置：** `__performance__/`

---

## 测什么

用两套**固定随机策略**（对齐 `userspace/strategies/demo/random_3pct`：`probability=0.03`、`seed=1`）测引擎跑得有多快。  
**按股票分包（entity）** 和 **按时间切片（slice）** 用不同命令分开跑；算法不同，**不要直接比谁更快**。

测试数据直接写入临时库（默认 DuckDB，目录 `.db/`），不经过 CSV。规模见 `scripts/cmd/config.py`（最大约 2000 股 × 3 年；跑测自动 25%/50%/100% 三档）。前提全文：[`reports/test_preconditions.md`](./reports/test_preconditions.md)。

## 做什么 / 不做什么

**做**

- `bpe`：按股票分包模式
- `bps`：按时间切片模式
- 断言机会数 > 0（随机基准必须走出 `is_opportunity`）

**不做**

- 不评价选股好不好（机会是确定性伪随机）
- 不做功能对错回归（那是 `__test__/`）
- 不追求还原真实行情
- 不与 `reports/0.4.0/` 空策略绝对值横比

---

## 基准策略（请勿改运行模式和随机 hooks 语义）

| 目录 | 模式 | 命令 |
|------|------|------|
| `scripts/test_strategies/entity_based/` | 按股票分包 | `bpe` |
| `scripts/test_strategies/slice_based/` | 按时间切片 | `bps` |

时间窗口和股票池由 `cmd/run.py` 按临时库里的数据集信息注入；策略文件本身保持稳定。

随机策略：每个交易日、每只股票约 3% 记为买入机会，并走止损/止盈/到期路径，用来压真实 tick 成本。  
slice 侧须覆盖 ``on_calendar_slice`` 返回当日样本 id（默认空列表不会进入 ``is_opportunity``）。

---

## 场景：按股票分包

| 项 | 内容 |
|----|------|
| **目的** | 全段时间一次装载时的总执行时间（含随机机会） |
| **命令** | `python devcli.py bpe` |
| **结果** | `reports/{BE版本}/entity_based/N{股票数}/{duckdb\|mysql\|pgsql}/` + `OVERALL.md` |

---

## 场景：按时间切片

| 项 | 内容 |
|----|------|
| **目的** | 按时间片读数据、推进日历时的总执行时间（含随机机会） |
| **命令** | `python devcli.py bps` |
| **结果** | `reports/{BE版本}/slice_based/N{股票数}/{duckdb\|mysql\|pgsql}/` + `OVERALL.md` |
| **关注** | 总执行时间、每只股票装载几次、一共切了几片、读数据进程数、预读排队深度 |
