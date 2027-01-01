# Data Source — 架构

**模块：** `modules.data_source` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

## 模块结构图

将「抓取第三方数据并落入项目表」拆为：**配置发现**（`DataSourceManager`）→ **Provider 池** → **Handler 实例** → **执行调度**（拓扑序、依赖注入）。单表 schema 以 **`DataManager`** 绑定表的 **`load_schema()`** 为唯一来源。
公开 Facade：**`DataSourceManager`**。

```text
modules.data_source/
├── __init__.py                 # 仅 DataSourceManager
├── contracts.py                # BaseProvider / DataSourceHooks / ApiJob* / map_columns
├── core/
│   ├── data_source_manager.py  # Facade 实现
│   ├── execution_scheduler.py
│   ├── enums.py / reserved_dependencies.py
│   ├── base_class / data_class / catalog / service /
│   └── **/__test__/            # 实现测就近
├── docs/                       # ARCHITECTURE 等；notes/BUFFER_PIPELINE.md
└── __test__/                   # 公开 API 契约测
```

| 层 | 职责 |
| --- | --- |
| Facade | `DataSourceManager`：renew / execute / 发现 |
| 调度 | `DataSourceExecutionScheduler`：拓扑序执行 |
| Handler / Provider | userspace 实现 + `core/base_class` |
| service | 日期范围、管线、持久化等 |

日期范围由 **`DateRangeService` + `date_range_helper` + `RenewCommonHelper`** 计算。

---

## 主路径

抓哪些、先抓谁，写在 userspace 的清单和每个来源的设置里。本模块按依赖排好顺序，一个接一个执行，再交给数据管理落表。表有哪些字段，以已经注册的那张表为准，这里不另存一份字段表。

```mermaid
sequenceDiagram
  participant Caller as 命令或界面
  participant Src as DataSourceManager
  participant Map as 清单与设置
  participant DB as DataManager
  Caller->>Src: renew 或 execute
  Src->>Map: 发现已启用的来源
  Src->>Src: 按依赖排成先后
  loop 每一个来源
    Src->>Src: 抓取并整理
    alt 试运行
      Src-->>Caller: 不写库
    else 正式
      Src->>DB: 写入已注册的表
    end
  end
```

本机默认用官网同步那一套配置。中转站自己抓取是另一套清单和处理，部署时会盖到同一目录。两套不要叠在一台日常使用的机器上。样本股票名单不在这里，抓的时候只按数据管理给出的名单过滤。

---

## 职责与边界（结论）

**In scope：** 配置发现、handler/provider 生命周期、调度与持久化钩子  
**Out of scope：** `DataKey` 契约（`data_contract`）；实盘下单；样本股票宇宙（`DataManager.sample_universe`）；Drupal 站点业务（`ntq_external`）

---

## 相关文档

- [API.md](../API.md)
- [glossary.yaml](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
