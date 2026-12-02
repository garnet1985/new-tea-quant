# Data Source 架构文档

**模块：** `modules.data_source` · **版本：** `0.4.1`

**最低支持核心版本：** `>=0.5.0`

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

## 数据流（若有）

```mermaid
flowchart TB
  M[DataSourceManager.execute]
  MAP[mapping DATA_SOURCES]
  CFG[handlers/.../settings.py]
  HK[DataSourceHooks 子类]
  H[BaseHandler 包装]
  S[DataSourceExecutionScheduler.run]
  P[pipeline / persistence]
  DM[DataManager]
  M --> MAP
  M --> CFG
  M --> HK
  HK --> H
  H --> S
  S --> P
  P --> DM
```

**Userspace 双包：** 官网续传（Desktop 默认，`ntq`）与中转站 crawl（`crawl_handlers.zip`）共用本模块；边界见 DEC-08。

---

## 职责与边界（结论）

**In scope：** 配置发现、handler/provider 生命周期、调度与持久化钩子  
**Out of scope：** `DataKey` 契约（`data_contract`）；实盘下单；样本股票宇宙（`DataManager.sample_universe`）；Drupal 站点业务（`ntq_external`）

---

## 相关文档

- [用户指南](./USER_GUIDE.md)
- [API.md](../API.md)
- [glossary.yaml](../glossary.yaml)
- [决策](./DECISIONS.md)
