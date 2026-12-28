# 回测引擎 — 性能测试（`__performance__/`）

**模块：** `modules.backtest_engine` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

用与 **userspace `demo/random_3pct` 同构的随机策略**测引擎跑得有多快（按股票分包 / 按时间切片 **分开测**）。  
固定 `probability=0.03` / `seed=1`，可重复；合成行情入库，不依赖真实行情库。

一次 `bpe`/`bps` 会按 `config.DEFAULT_STOCK_COUNT` 自动跑 **三档**（25%/50%/100%），
并写 `OVERALL.md`（趋势、线性、固定成本 T0）。

| 命令 | 测哪一种 | 策略目录 |
|------|----------|----------|
| `devcli.py bpe` | 按股票分包（entity）三档 | `test_strategies/entity_based` |
| `devcli.py bps` | 按时间切片（slice）三档 | `test_strategies/slice_based` |
| `… --db mysql` | 同上，改用 MySQL | 读 userspace 的 mysql 配置 |
| `… --db pgsql` | 同上，改用 PostgreSQL | 读 userspace 的 postgresql 配置 |

两套策略只差 `simulation.execution.mode`；hooks / 概率与 demo 随机策略对齐。优化引擎后分别对比**总执行时间**才有意义。两种模式不要直接比谁更快。

## 与历史报告 / 真盘对照

| 来源 | 策略 | 数据 | 用途 |
|------|------|------|------|
| `reports/0.4.0/` | **空策略**（无机会） | 合成库 | 历史归档；**勿与现基准比绝对值** |
| `reports/{≥0.6.2}/` | **随机策略** | 合成库分档 | 正式 BE 回归基准 |
| `cli.py se random_3pct` | 同 hooks | 真实行情全市场 | 产品体感 / 吞吐抽查 |

## 数据（直接写入，无 CSV）

`db_creation.py` 建临时库后**直接写入**合成行情：

- 股票编号：`000000` … 连续编号（入库=最大股票数）
- 日历：周末休市，工作日开市
- K 线：固定规律价格（测快慢够用）
- ST：不写（空表；fixture 关闭 risk 注入）
- 跑测：同库截取前 N 只做分档，不反复 seed

规模见 [`scripts/cmd/config.py`](./scripts/cmd/config.py)。数据规模没变时，`--reuse` 会跳过重建。

## 目录

```text
__performance__/
├── README.md
├── CASES.md
├── reports/
│   ├── test_preconditions.md
│   ├── REPORT_TEMPLATE.md     # 字段说明
│   ├── CASE_REPORT.md         # 单档 fill 模版（{{:token}}）
│   ├── OVERALL_TEMPLATE.md    # 总览 fill 模版
│   └── {BE版本}/
│       └── {entity_based|slice_based}/
│           ├── OVERALL.md
│           └── N{500|1000|…}/{duckdb|mysql|pgsql}/
├── scripts/
│   ├── test_strategies/       # 随机策略 fixture（勿改 hooks 语义）
│   │   ├── entity_based/
│   │   └── slice_based/
│   └── cmd/
│       ├── db_creation.py     # 建库 + 直接写入（duckdb / mysql / postgresql）
│       ├── mysql_support.py
│       ├── postgresql_support.py
│       ├── run.py
│       ├── synthetic.py
│       ├── clean_up.py
│       └── …
├── .db/                       # 临时库（gitignore）
└── results/_local/            # 旧本地草稿（gitignore；正式报告在 reports/{版本}/）
```

## 如何运行

```bash
python devcli.py bpe              # 按股票分包（默认 duckdb）
python devcli.py bps              # 按时间切片
python devcli.py bpe --db mysql   # MySQL（需 userspace 配置）
python devcli.py bps --db pgsql   # PostgreSQL（需 userspace 配置）
python devcli.py bpc              # 清理临时库和本地结果
```

或直接：

```bash
python core/modules/backtest_engine/__performance__/scripts/cmd/db_creation.py --reuse
python core/modules/backtest_engine/__performance__/scripts/cmd/run.py entity_based
python core/modules/backtest_engine/__performance__/scripts/cmd/run.py slice_based
```

测试前提见 [`reports/test_preconditions.md`](./reports/test_preconditions.md)。
