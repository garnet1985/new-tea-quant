# Strategy — 架构

**模块：** `modules.strategy` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

## 职责与边界（结论）

`modules.strategy` 对外仅暴露 **`Strategy`**：机会扫描、模拟三步（enum / price / portfolio）、决策者回放、结果摘要与策略发现。引擎经 BacktestEngine `RunCallbacks` 挂入回测；可变业务状态挂在 `JobContext.init`。

**负责**

- 策略包发现与 Facade 编排（指纹 → 缓存 → Pipeline）
- Scanner / Enumerator / PriceFactor / Portfolio 引擎与报告
- 决策者模式（enum version 下回放；人替换选谁 / 买多少）
- userspace hooks 契约（`StrategyHooks` / `StrategyContext`）
- 模拟产物路径与磁盘 version registry

**不负责**

- 不另起平行于 BacktestEngine 的调度 / Timeline / JobSession
- 不 deep-export 引擎实现（跨模块优先 `Strategy` + `contracts`）
- 不把归因拆成与 strategy 平级的模块；统计原语在 `modules.analysis`，无调度、无读盘
- 不在单次回测里顺便归因

硬约束细节见 [DECISIONS.md](./DECISIONS.md) 与 [notes/BOUNDARY_NOTES.md](./notes/BOUNDARY_NOTES.md)。

---

## 模块结构图

```text
strategy/
├── __init__.py              # 导出 Strategy
├── contracts.py             # hooks / 枚举 / 共享数据类
├── API.md / glossary.yaml
├── __test__/test_api.py     # 公开契约
└── core/
    ├── strategy.py          # Facade 实现
    ├── enums.py
    ├── hooks/
    ├── helpers/
    ├── services/            # discovery, entity_loader, fingerprint, artifacts, package, progress
    └── engines/
        ├── scanner/         # pipeline + job_builder / executor
        ├── enumerator/      # entity_based / slice_based
        ├── price_factor/
        ├── portfolio/       # 不走 BE
        ├── decision_maker/  # 资金回放；人替换选谁/买多少；不进 SimulateKind
        ├── analyzer/        # 归因编排：pipeline + steps/campaign
        ├── rolling/         # 滚动对照；口径见 docs/notes/ROLLING.md
        └── shared/
```

---

## 架构图

```mermaid
flowchart TB
  Caller --> Facade[Strategy]
  Facade --> Scan[ScannerPipeline]
  Facade --> Sim[simulate 指纹/缓存]
  Sim --> Enum[EnumeratorPipeline]
  Sim --> Price[PriceFactorPipeline]
  Sim --> Port[PortfolioPipeline]
  Enum --> BE[BacktestEngine]
  Price --> BE
  Facade --> Disc[DiscoveryService]
  Facade --> Attr[AttributionPipeline]
  Attr --> Camp[steps/campaign]
  Camp --> Sim
  Camp --> Analysis[modules.analysis]
```

---

## 主路径

一次回测是一个版本号。机会盘点、价格、资金三步共用这个号。机会盘点和价格走回测引擎的时间推进；资金层不走那套调度。平时回测不顺便做归因。

```mermaid
sequenceDiagram
  participant User as 界面或命令
  participant St as Strategy
  participant Eng as 回测引擎
  User->>St: 扫描或模拟
  St->>St: 用生效设置算指纹
  alt 同一指纹已有结果
    St-->>User: 用已有版本
  else 要新跑
    St->>Eng: 机会盘点，需要时再跑价格
    St->>St: 资金层单独算
    St-->>User: 写入这个版本
  end
```

三步问的不是同一件事。机会盘点看有没有信号。价格看去掉挤在一起的信号之后，一笔能不能赚钱。资金看有限的钱有没有买到该买的。

归因是另一次对照：其余保持当前设置，只改一个数，看这一层的曲线。`sea`、`spa`、`soa` 共用一套副本，命令只决定补到哪一层。副本号是「主号-attr序号」，不占用正式版本号。资金分配不进这套副本，单独再扫一轮，并复用已有的机会盘点。

```mermaid
sequenceDiagram
  participant User as 界面或命令
  participant St as Strategy
  User->>St: 归因到某一层
  St->>St: 把声明的轴展成副本
  St->>St: 只补这一层，缺的上游先补
  St-->>User: 敏感度排名和这条曲线
```

要扫的阈值写在设置里，一次回测内是常数。机会成立当时的读数来自当天快照；钩子自己算出、设置里没有的量，用 capture 记下。换了策略版本之后，上一版的对照报告还在，但不再当作当前这份。

## 归因落盘

```text
{strategy}/results/attribution/
  meta.json
  {n}/
    group_meta.json
    enum/ | price/ | portfolio/
```

---

| 组件 | 职责 |
|------|------|
| BE | jobs 调度、Timeline、`JobContext`、slice 装载 |
| Strategy 引擎 | JobBuilder + JobExecutor + Pipeline |

portfolio 不用 BE；price_factor 业务在 after_task 事件回放。

---

## 相关文档

- [API.md](../API.md)
- [glossary.yaml](../glossary.yaml)
- [设计](./DESIGN.md)
- [VERSIONING.md](./VERSIONING.md)
- [BOUNDARY_NOTES.md](./notes/BOUNDARY_NOTES.md)
- [价格三层：qfq 信号 / hfq ROI / raw 成交](./notes/PRICE_LAYERS.md)
- [资金层日频盯市风险比（未实现）](../core/engines/portfolio/docs/DAILY_MTM_RISK_RATIOS.md)
- [决策者模式：资金回测回放](./notes/DECISION_MAKER.md)
- [跨策略决策模拟（0.5.1）](./notes/DECISION_MAKER_CROSS.md)
- [决策](./DECISIONS.md)
- [用户指南](./USER_GUIDE.md)
