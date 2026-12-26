---
title: NTQ 约定
aliases:
  - conventions
  - naming
  - paths
  - rules
  - 约定
  - 路径
  - 命名
summary: NTQ 的路径、命名、CLI 缩写与配置合并约定。
---

# NTQ 命名规范与约定

## 路径规范

### 用户路径

策略在 `userspace/strategies/`。标签、表、契约、数据源、后处理、序列关系、Agent 覆盖默认写在 `userspace/extension/`。自定义模块若自带同类内容，放在 `userspace/modules/<id>/core/<kind>/`。发现时：`data_source` 先扫官网续传 `core/modules/ntq_external/core/data_source/`，再扫 `extension/`，再扫已启用模块的 `core/`；其余 kind 先扫 `extension/`，再扫已启用模块的 `core/`。

| 类型     | 路径                                                 | 最小文件                           |
| ------ | -------------------------------------------------- | ------------------------------ |
| 策略     | `userspace/strategies/{name}/`                     | `strategy.py` + `settings.py`  |
| 标签场景   | `userspace/extension/tags/{name}/`                | `tag.py` + `settings.py`       |
| 数据契约   | `userspace/extension/data_contract/{name}/`       | `declaration.py` + `contract.py`（`data_keys.py` 登记） |
| 数据源    | `userspace/extension/data_source/handlers/{name}/` | `handler.py` + `settings.py`（登记在 `mapping.py`） |
| 数据表    | `userspace/extension/tables/{name}/`              | `schema.py`（+ 可选 `model.py`）   |
| 后续处理适配器 | `userspace/extension/adapters/{name}/` | `adapter.py` |
| 后续处理声明 | `userspace/extension/post_processors/{key}/` | `post_processor.json` |
| 大模型供应商 | `userspace/system/config/llm_providers/{name}/` | `config.py` + `api_key.txt` |
| Agent 本机覆盖 | `userspace/extension/agent/` | tools / templates / prompts |
| 官网续传数据源 | `core/modules/ntq_external/core/data_source/` | `mapping.py` + handlers / providers |
| 序列关系场景 | `userspace/extension/series_relation/{key}/` | `settings.py` + `results/` |

### 系统配置路径

| 配置            | 路径                                                                   |
| ------------- | -------------------------------------------------------------------- |
| 数据设置          | `userspace/system/config/data/data.json`                                  |
| 数据库类型         | `userspace/system/config/database/common.json`                       |
| DuckDB 配置     | `userspace/system/config/database/duckdb.json`                       |
| MySQL 配置      | `userspace/system/config/database/mysql.json`                        |
| PostgreSQL 配置 | `userspace/system/config/database/postgresql.json`                   |
| 性能参数          | `userspace/system/config/worker/worker.json`（可选，覆盖默认）                       |
| DuckDB 数据库文件  | `userspace/system/db/data.duckdb` / `tag.duckdb` / `strategy.duckdb` |

### 内置路径

| 内容         | 路径                                         |
| ---------- | ------------------------------------------ |
| 内置表 schema | `core/tables/{category}/`                  |
| 默认配置       | `core/default_config/database/`            |
| 演示策略       | `userspace/strategies/demo/`               |
| 脚手架模板     | `userspace/system/templates/`              |
| 配置示例       | `userspace/strategies/settings_example.py` |

## 命名规范

### 策略

- 策略 key：`snake_case`，如 `rsi_v1`、`macd_golden_cross`

- 策略目录名：和 `meta.key` 一致。`python cli.py -n NAME` 只复制模板，**不会**把已有的 `meta.key` 改成 NAME（模板仍是 `empty_strategy`），创建后立刻改掉

- 类名：`PascalCase`，如 `RsiV1Strategy`

- CLI 引用：`--strategy rsi_v1` 或 `--strategy demo/rsi_v1`

### 标签

- 场景 key：`snake_case`，如 `volume_surge`、`industry_map`

- settings 里的 `meta.key` 是唯一标识

### 数据表

- 表名：`snake_case`，如 `stock_kline_daily`、`dragon_typer`

- schema 文件里的 `table_name` 字段必须和目录名一致

- storage\_domain：`data` / `tag` / `strategy`（对应三个 DuckDB 文件）

### DataKey

- 格式：`{domain}.{entity}.{frequency}`，如 `stock.kline.daily`、`market.index.daily`

- 在 `data_contract/contracts.py` 的 `DATA_KEY` 枚举中注册

## 配置合并规则

### 深度合并（大部分配置）

用户配置和默认配置逐层合并：

- 用户有的字段覆盖默认值

- 用户没有的字段用默认值

- 列表/字典递归合并

适用：`data.json`、`worker.json`、`database/*.json`

### 浅层覆盖（特殊字段）

用户值完全替换默认值，不追加：

- `benchmark_stock_index_list`：用户写了就完全替换默认指数列表

### 策略 settings.py

- 不和 `data.json` 等全局配置合并

- 加载时会对缺块补默认，省略某些块也能跑；新建仍应用模板写全（`data` / `goal` / `simulation` / `portfolio`），不要只留 `meta.key`
- 费率不在策略 `settings.py`：SSOT 是当前市场的 `market_rules` → `costs.fee_components`；旧 `settings.fees` 加载时会被忽略并剥掉

- **助手文档厚度**：用户怎么用，写在本知识库正文里，用白话。架构、设计和决策给维护者看。冲突时以代码和当前配置为准。

- 钩子里顶层 `open/close` 已是前复权

## CLI 命令规范

### 入口

- 用户命令：`python cli.py`

- 开发命令：`python devcli.py`

- 旧命令 `python start-cli.py` 已废弃

### 命令格式

```
python cli.py xx [-f] [--strategy NAME] [--param value]
```

- `xx`：命令缩写（如 `sp` = strategy\_price\_factor）

- `-f`：全局强制刷新/重算

- `-n PATH`：全局从模板新建

- `--verbose`：详细日志

### 命令缩写对照

| 缩写    | 全称                         | 用途       |
| ----- | -------------------------- | -------- |
| `sim` | strategy\_simulate         | 一次跑完机会盘点、价格、资金 |
| `se`  | strategy\_enumerate        | 第一步：机会盘点   |
| `sp`  | strategy\_price\_factor    | 第二步：价格因子 |
| `so`  | strategy\_portfolio        | 第三步：组合模拟 |
| `sr`  | strategy\_rolling          | 滚动对照（读 rolling.py，须先完成三层） |
| `sd`  | strategy\_decision         | 第四步：决策者  |
| `sdl` | strategy\_decision\_list   | 列出决策者会话  |
| `sdd` | strategy\_decision\_delete | 删除决策者会话  |
| `c`   | scan                       | 扫描机会     |
| `r`   | renew                      | 更新数据     |
| `t`   | tag                        | 执行标签     |
| `ex`  | export\_strategy           | 导出策略包    |
| `im`  | import\_strategy           | 导入策略包    |
| `id`  | import\_data               | 导入数据包    |
| `u`   | update                     | 升级 core  |
| `v`   | version                    | 查看 NTQ 核心版本 |
| `sdv` | strategy\_delete\_version  | 删除版本     |

### 易混命令

- 跑回测用 `sim` / `se` / `sp` / `so`。滚动对照是 `sr`。

- `v` 只打印 NTQ 核心版本，不是策略回测 version 列表

- 报告在 `{strategy}/results/simulations/{vid}/`（`enum/` `price/` `portfolio/`），**没有** `reports/` 目录

## 版本规范

- NTQ **产品版本** SSOT：`core/system.json` 的 `version`（助手用 `lookup_product_version` 读取，勿手写死号）
- 各能力 **模块版本**：`core/modules/<name>/module_info.yaml` 的 `version`（可与产品版本不同，例如 agent 0.6.1 vs 产品 0.6.2）
- 0.x 阶段 API 不保证稳定；1.0 之后 API 基本稳定
- 升级方式：下载新代码，保留 `userspace/`，其他文件替换

## 策略钩子命名

- 方法名：`snake_case`，如 `is_opportunity`、`on_calendar_slice`

- `is_` 前缀：布尔判断，如 `is_stop_loss`、`is_take_profit`

- `on_` 前缀：事件回调，如 `on_calendar_slice`

## 配置字段命名

- `snake_case`：所有字段名

- `is_enabled`：布尔开关

- `max_xxx`：上限

- `min_xxx`：下限

- `xxx_rate`：比率

- `xxx_size`：大小/数量

- `xxx_mode`：模式枚举

## 错误处理约定

- 数据缺失时返回 `None` 或空列表，不抛异常

- 策略钩子里取数：base 用 `records.latest`，其它 data key 用 `records.series(data_key)`

- 指标在 `settings.data.base.indicators` 声明，钩子读 K 线字段。不要手写 EMA，不能对 dict 列表做减法

- CLI 命令失败时返回非零退出码

- 回测中单个 job 失败时跳过并记录到 `failed_jobs`

## 数据库约定

- DuckDB 是默认数据库，零配置

- MySQL / PostgreSQL 需要额外安装和配置

- 三种数据库的表结构一致，schema.py 通用

- 环境变量可覆盖配置文件：`DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`

- API key 类配置走环境变量，不存配置文件


## 文档写作规范（给所有写语料的人和 AI）

语料的读者有两个：用户，和替用户回答问题的 AI 助手。AI 的回答质量直接受语料文风影响——语料里不解释的词，助手就会原样搬给用户。因此：

1. **白话先行**：先用人话把「这是什么、解决什么问题、什么时候用」讲清楚，再上技术细节。读者是第一次接触这个概念的用户。
2. **术语首次出现必须解释**：盯市、POC、切片、指纹……第一次出现时用一句话说清（可以带括号或单独一行）。同一个词不允许「全文用过十次但从未定义」。
3. **两类内容分开写、不要混腔**：
   - **解释**（给用户看、会被助手转述）：白话、有原因、讲「为什么」；
   - **操作契约**（给助手执行的规则，如写盘纪律、工具步骤）：精确、简短、祈使句。契约不需要白话，但也不能写成谜语。
4. **症状要写**：排障类内容必须写「用户会看到什么」（报错原文、症状现象），因为用户是拿着症状来问的，不是拿着术语来问的。
5. **反例要配对**：写「不要这样写」时，同一张表里给出「要这样写」和原因。只吓唬不给路，读者记不住。
6. **禁止自造缩写**：POC 这类行业缩写首次出现写全称；产品内部昵称（如「三层」「四步」）首次出现时点明指哪几层/哪几步。
