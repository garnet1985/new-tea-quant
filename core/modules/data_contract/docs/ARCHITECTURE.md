# Data Contract — 架构

**模块：** `modules.data_contract` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

## 模块结构图

将「策略/标签声明的数据依赖」收敛为 **`DATA_KEY` → declaration + contract`**，经 **发现 → 签发 → 填充 →（时序）PIT 游标** 交付。公开 Facade 为 **`ContractIssuer`**。

```text
modules.data_contract/
├── __init__.py              # 仅 ContractIssuer（Facade）
├── data_contract.py         # Facade 实现入口（re-export ContractIssuer）
├── contracts.py             # DATA_KEY / 基类 / 专用子类（无 Issuer）
├── core/
│   ├── discovery/           # ContractIssuer 实现
│   ├── base/                # Base*Contract、BaseContract、CursorState
│   └── data_contracts/<key>/
│       ├── declaration.py   # 必需
│       ├── contract.py      # 必需（meta.contract 实现类）
│       ├── issued.py        # 可选：meta.issued_class 自定义句柄子类
│       └── schema.py        # 可选：松散 schema.fields
├── docs/
└── __test__/                # 公开 API 契约测
```

| 层 | 包 | 职责 |
| --- | --- | --- |
| Facade | 包根 / `ContractIssuer` | `issue`、discover、get_contract |
| 类型 | `contracts.py` | `DATA_KEY`、基类、专用句柄（如 `StockStPeriodsIssued`） |
| 基类 | `core/base/` | meta/runtime/specific；`until` / `fill_in_data` |
| 实现 | `core/data_contracts/<key>/` | declaration + contract；可选 `issued.py` |

---

## 架构图

```mermaid
flowchart TB
  Caller --> Issuer[ContractIssuer]
  Issuer --> Disc[discovery]
  Disc --> Decl[declaration + contract]
  Issuer --> Base[BaseDataContract]
  Base --> Impl[BaseContract]
  Impl --> DM[data_manager / 直读表]
  Base --> PIT[until as_of]
```

---

## 主路径

策略或标签只声明要哪一个数据键。签发得到一份句柄，填充时才真正去读。有时间轴的数据再用「截至某一天」把还没到的日子挡在外面。

```mermaid
sequenceDiagram
  participant Caller as 策略或标签
  participant Issuer as ContractIssuer
  participant Store as 本地库
  Caller->>Issuer: issue 数据键
  Issuer-->>Caller: 句柄
  Caller->>Issuer: 填充
  alt 全市场共用
    Issuer->>Store: 读一次
  else 按股票
    Issuer->>Store: 按股票读
  end
  opt 这份数据有时间轴
    Caller->>Issuer: until 截至某一天
    Issuer-->>Caller: 这一天之后的不可见
  end
```

同一键可以签发多次，每次是一份新句柄。没有时间轴的数据（名单、对照表）没有「截至某一天」这一步。

自己加的数据放在 userspace：一个键、一份声明、一份读取实现。按股票的还要写明它属于哪份名单。改完后当前进程仍用旧发现结果，要重新扫描或重启才换成新的。系统自带的键默认只读。

---

## 职责与边界（结论）

**负责：** DATA_KEY 白名单、签发、`meta.contract` 取数、可选 `save`/`save_batch` 写回、松散 schema 边界校验、时序 `until`、userspace 契约脚手架  
**不负责：** DB DDL/SQL 引擎（`infra.db` / `data_manager`）；策略/标签编排与回测调度；系统 key 的默认落库（仍走 data_source / Model）

---

## 相关文档

- [API.md](../API.md)
- [glossary.yaml](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
