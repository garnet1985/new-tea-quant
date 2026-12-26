# Backtest Engine — 架构

**模块：** `modules.backtest_engine` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

回测调度 Facade：对 tag / strategy 提供统一的 **probe → plan → execute → monitor** 流水线。业务语义经 `RunCallbacks`（`on_task_start` / `on_tick` / `on_task_complete` 等）注入；engine 只管并发、内存预算与执行编排。钩子只表示时间点，不暗示业务动作。

---

## 职责与边界（结论）

| 负责 | 不负责 |
|------|--------|
| 两种执行模式（entity_based / slice_based） | 业务计算与入库 |
| Job 契约校验、dispatch 规划、探针 | 读取 global `worker.json` dispatch |
| ProcessPool（entity）/ 主进程 orchestrator（slice） | 数据源任务调度 |
| `RunCallbacks`、内置进度、`RunResult` | 用户 settings 中的 performance 覆盖 |

**公开 API 边界：**

| 公开 | 内部（勿跨模块 import） |
|------|-------------------------|
| `BacktestEngine` | `EntityPlanner`, `SliceExecutor`, … |
| `contracts.*` | `core/schedule/*`, `core/performance/*`（除经 contracts 导出者） |

契约细节见根目录 `API.md` 与 `glossary.yaml`。

---

## 架构图

应用层经 Facade 分到两种 schedule；细节见下方目录树。

```mermaid
flowchart TB
  App[tag / strategy] --> BE[BacktestEngine]
  BE --> Ent[entity_based]
  BE --> Slice[slice_based]
  Ent --> Shared[shared / timeline / performance]
  Slice --> Shared
  Shared --> Infra[infra.machine_capacity / db pool]
```

## 模块结构图

**目录树：**

```text
backtest_engine/
├── README.md / API.md / QUICKSTART.md
├── backtest_engine.py       # Facade
├── contracts.py             # 跨模块契约 re-export
├── glossary.yaml
├── module_info.yaml
├── core/
│   ├── shared/              # jobs, types, modes, progress, …
│   ├── performance/         # settings, profiler, worker_profile/
│   ├── timeline/            # Timeline 发布 / drive / worker
│   └── schedule/
│       ├── entity_based/    # pipeline / planner / probe / executor / monitor
│       └── slice_based/     # + orchestrator / reader_pool / slice_width
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DECISIONS.md
│   └── SLICE_BASED_ALGORITHM.md  # slice_based 算法 SOT（硬约束）
├── __test__/                # 含 test_api.py；用例索引见 TEST_CASES.md
└── __performance__/         # 随机策略性能基线（非公开 API；对齐 random_3pct）
```

---

## 主路径

有任务时先备好时间轴。两条路都是校验、规划、执行、收回结果。引擎不算买卖，只在时间点上调用业务给的钩子。进度四段始终在算：准备 2%、规划 2%、执行 94%、收尾 2%。是否打到终端由调用方开关控制。

```mermaid
sequenceDiagram
  participant App as tag 或 strategy
  participant Eng as BacktestEngine
  App->>Eng: run
  Eng->>Eng: 校验任务并备好时间轴
  alt 按标的并行
    Eng->>Eng: 看机器容量，决定同时跑几只
    Eng->>App: 每进一步调用钩子
    Eng->>Eng: 内存紧就减少同时在跑的数量
  else 按时间片
    Eng->>Eng: 先探针，再定片宽和预读
    loop 每一片
      Eng->>Eng: 装入这一片，用完释放
      Eng->>App: 这一片上调用钩子
    end
  end
  Eng-->>App: 完成了多少、成功还是失败
```

按时间片时，有多少正式片就必须读多少次库，不能一上来把整个窗口装进内存。算法约束见 [SLICE_BASED_ALGORITHM.md](./SLICE_BASED_ALGORITHM.md)。性能参数来自引擎默认值加上 tag 或 strategy 自己的 dispatch 配置，不读用户策略设置里的 performance，也不读全局 worker 配置里的调度段。

---

## 依赖（结论）

- `core.infra.machine_capacity` — CPU/内存预算
- `Db.duckdb.worker_pool`（`core.infra.db`）— 可选 DuckDB 进程池包装
- Python `concurrent.futures.ProcessPoolExecutor`（entity_based 外层池）

---

## 相关文档

- [README.md](../README.md)
- [公开 API](../API.md)
- [SliceBased 算法 SOT](./SLICE_BASED_ALGORITHM.md)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
